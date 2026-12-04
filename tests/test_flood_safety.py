"""Offline regression cases for flood guidance and authenticated alerting."""
import contextlib
import copy
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

import check_alerts as alerts
import generate_dashboard as dashboard
import ingest_realtime as ingest
import micro_topography as topography
import resident_ui
from runtime_safety import assess_status, atomic_write_json, parse_timestamp


def fixture(stage=1.0, forecast_stage=None, rain=0.0):
    now = datetime.now(timezone.utc)
    hour = now.replace(minute=0, second=0, microsecond=0)
    hours = [hour + timedelta(hours=i) for i in range(49)]
    forecast_stage = stage if forecast_stage is None else forecast_stage
    ingest.SOURCE_HEALTH.clear()
    timeline = ingest.build_forecast_timeline(
        [{'datetime_utc':h, 'forecast_stage_mllw_ft':forecast_stage} for h in hours],
        [{'datetime_utc':h, 'wind_speed_mph':0.0, 'wind_dir_deg':0.0} for h in hours],
        [], [], {h:rain for h in hours})
    return ingest.generate_latest_status(
        ware_obs=[{'datetime_utc':now, 'stage_mllw_ft':stage}], fcst_timeline=timeline)


class FloodSafetyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.state_file = str(Path(self.directory.name) / 'state.json')
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_healthy_fixture_and_fresh_all_clear(self):
        status = fixture()
        self.assertEqual(assess_status(status)['state'], 'healthy')
        atomic_write_json(self.state_file, {'active_event':True})
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
        self.assertIn('Modeled hazard ended', send.call_args.kwargs['title'])
        self.assertFalse(json.loads(Path(self.state_file).read_text())['active_event'])

    def test_missing_sources_never_clear_active_event(self):
        status = ingest.generate_latest_status(fcst_timeline=ingest.build_forecast_timeline([],[],[],[],{}))
        atomic_write_json(self.state_file, {'active_event':True})
        with patch.object(alerts, 'send_ntfy_push') as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
        send.assert_not_called()
        self.assertTrue(json.loads(Path(self.state_file).read_text())['active_event'])
        self.assertEqual(status['current_conditions']['flood_risk_tier'], -1)
        self.assertEqual(status['current_conditions']['vehicle_passability_code'], 'UNKNOWN')
        self.assertIsNone(status['current_conditions']['estimated_local_flood_depth_in'])

    def test_stale_observations_and_pipeline_never_clear(self):
        for field in ('observation_timestamp_local', 'status_generated_at_utc'):
            status = fixture()
            stamp = (datetime.now(timezone.utc)-timedelta(days=3)).isoformat()
            if field.startswith('observation'):
                status['current_conditions'][field] = stamp
            else:
                status[field] = stamp
            atomic_write_json(self.state_file, {'active_event':True})
            with patch.object(alerts, 'send_ntfy_push') as send:
                alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            send.assert_not_called()

    def test_incomplete_weather_or_rain_never_clear(self):
        # A few missing hours are tolerated; losing 5+ of 48 blocks all-clear.
        for flag in ('weather_available', 'precipitation_available'):
            status = fixture()
            for row in status['forecast_hourly_timeline'][:5]:
                row[flag] = False
            atomic_write_json(self.state_file, {'active_event':True})
            with patch.object(alerts, 'send_ntfy_push') as send:
                alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            send.assert_not_called()

    def test_small_forecast_gaps_still_allow_all_clear(self):
        # 2 missing hours surrounded by safe guidance must not wedge the all-clear.
        for flag in ('weather_available', 'precipitation_available'):
            status = fixture()
            for row in status['forecast_hourly_timeline'][:2]:
                row[flag] = False
            self.assertTrue(assess_status(status)['alerts_all_clear_allowed'])

    def test_forecast_gap_near_high_water_blocks_healthy(self):
        # A missing hour adjacent to near-action-stage water could hide a crest.
        status = fixture(1.0, 3.9)
        rows = status['forecast_hourly_timeline']
        rows[10]['forecast_stage_mllw_ft'] = ""
        self.assertFalse(assess_status(status)['forecast_available'])
        self.assertFalse(assess_status(status)['alerts_all_clear_allowed'])

    def test_missing_forecast_hour_never_clear(self):
        status = fixture()
        for _ in range(5):
            status['forecast_hourly_timeline'].pop(8)
        self.assertFalse(assess_status(status)['alerts_all_clear_allowed'])

    def test_severe_page_cannot_call_impassable_safe(self):
        status = fixture(5.2)
        self.assertEqual(status['current_conditions']['vehicle_passability_code'], 'RED')
        page = dashboard.build_index_html(status, [], [])
        self.assertNotIn('PASSABLE & SAFE', page)
        self.assertNotIn('All access routes dry. Safe for low clearance sedans.', page)
        self.assertIn('never enter floodwater', page)

    def test_forecast_hazard_controls_vehicle_cards(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        self.assertIn('never enter floodwater', page)
        self.assertNotIn('Ground clearance adequate for current and peak tides.', page)

    def test_community_zones_seamless_tiling_no_gaps(self):
        """Verify micro-topography prediction zones tile the community perimeter with 0 gaps and 0 overlaps."""
        page = dashboard.build_index_html(fixture(), [], [])
        import re
        m_perim = re.search(r'const communityPerimeterCoords = \[([\s\S]*?)\];', page)
        self.assertIsNotNone(m_perim)
        p_pts = [[float(x), float(y)] for x, y in re.findall(r'\[([0-9.-]+),\s*([0-9.-]+)\]', m_perim.group(1))]

        m_zones = re.search(r'const communityZones = \[([\s\S]*?)\];\s*// 3\.', page)
        self.assertIsNotNone(m_zones)
        zone_matches = re.findall(r'coords:\s*\[([\s\S]*?)\]\s*\}', m_zones.group(1))
        self.assertEqual(len(zone_matches), 5)

        def poly_area(pts):
            n = len(pts)
            area = 0.0
            for i in range(n):
                j = (i + 1) % n
                area += pts[i][1] * pts[j][0] - pts[j][1] * pts[i][0]
            return abs(area) / 2.0

        p_area = poly_area(p_pts)
        sum_zone_areas = sum(poly_area([[float(x), float(y)] for x, y in re.findall(r'\[([0-9.-]+),\s*([0-9.-]+)\]', zm)]) for zm in zone_matches)
        self.assertAlmostEqual(p_area, sum_zone_areas, places=9)

    def test_rain_flooded_road_blocks_sedans_and_escalates(self):
        status = fixture(4.3, rain=3.0)
        row = status['forecast_hourly_timeline'][0]
        self.assertGreater(row['sector_road_depth_in'], 3.5)
        self.assertIn(row['vehicle_passability_code'], ('ORANGE', 'RED'))
        self.assertGreaterEqual(row['risk_tier'], 2)

    def test_low_stage_rain_hazard_is_not_tier_zero(self):
        status = fixture(3.95, rain=6.0)
        self.assertGreater(status['forecast_48h_outlook']['peak_risk_tier'], 0)

    def test_nws_explicit_calm_without_direction_has_complete_coverage(self):
        now = datetime.now(timezone.utc)
        hour = now.replace(minute=0, second=0, microsecond=0)
        hours = [hour + timedelta(hours=i) for i in range(49)]
        raw = {'properties': {'periods': [
            {'startTime': h.isoformat(), 'windSpeed': '0 mph', 'windDirection': ''}
            for h in hours]}}
        with patch.object(ingest, 'fetch_json', return_value=raw):
            wind = ingest.fetch_nws_hourly_forecast()
        self.assertIsNone(wind[0]['wind_dir_deg'])
        ingest.SOURCE_HEALTH.clear()
        timeline = ingest.build_forecast_timeline(
            [{'datetime_utc': h, 'forecast_stage_mllw_ft': 1.0} for h in hours],
            wind, [], [], {h: 0.0 for h in hours})
        for row in timeline:
            self.assertTrue(row['weather_available'])
            self.assertEqual(row['along_bay_wind_mph'], 0.0)
            self.assertEqual(row['cross_bay_wind_mph'], 0.0)
            self.assertEqual(row['nws_wind_cardinal'], 'Calm')
            self.assertEqual(row['nws_wind_dir_deg'], '')
        status = ingest.generate_latest_status(
            ware_obs=[{'datetime_utc': now, 'stage_mllw_ft': 1.0}], fcst_timeline=timeline)
        quality = assess_status(status)
        self.assertEqual(quality['forecast_hours_available'], 48)
        self.assertTrue(quality['alerts_all_clear_allowed'])

    def test_nonzero_or_missing_speed_without_direction_stays_unknown(self):
        hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        for speed in (5.0, None, -1.0, float('nan')):
            wind = [{'datetime_utc': hour, 'wind_speed_mph': speed, 'wind_dir_deg': None}]
            timeline = ingest.build_forecast_timeline(
                [{'datetime_utc': hour, 'forecast_stage_mllw_ft': 1.0}], wind, [], [], {hour: 0.0})
            self.assertFalse(timeline[0]['weather_available'])
            self.assertEqual(timeline[0]['along_bay_wind_mph'], '')

    def test_missing_wind_period_is_not_inferred_calm(self):
        hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        timeline = ingest.build_forecast_timeline(
            [{'datetime_utc': hour, 'forecast_stage_mllw_ft': 1.0}], [], [], [], {hour: 0.0})
        self.assertFalse(timeline[0]['weather_available'])
        self.assertEqual(timeline[0]['nws_wind_speed_mph'], '')

    def test_compound_scenario_bounds_enclose_central_estimate(self):
        status = fixture(4.3, rain=3.0)
        for row in status['forecast_hourly_timeline']:
            self.assertLessEqual(row['compound_flood_depth_q10_in'], row['compound_flood_depth_in'])
            self.assertGreaterEqual(row['compound_flood_depth_q90_in'], row['compound_flood_depth_in'])
        page = dashboard.build_index_html(status, [], [])
        self.assertNotIn('80% confidence interval', page)
        self.assertIn('uncalibrated scenario range', page.lower())

    def test_peak_stage_and_depth_times_are_independent(self):
        status = fixture(1, 4.4)
        rows = status['forecast_hourly_timeline']
        rows[1]['forecast_stage_mllw_ft'] = 4.8
        rows[2]['compound_flood_depth_in'] = 20
        result = ingest.generate_latest_status(fcst_timeline=rows)['forecast_48h_outlook']
        self.assertEqual(result['peak_forecast_stage_time_local'], rows[1]['timestamp_local'])
        self.assertEqual(result['peak_depth_time_local'], rows[2]['timestamp_local'])
        self.assertEqual(result['peak_estimated_flood_depth_in'], 20)

    def test_missing_page_renders_unknown_and_has_age_guard(self):
        status = ingest.generate_latest_status(fcst_timeline=[])
        for build, args in [(dashboard.build_index_html,([],[])), (dashboard.build_alerts_html,()),
                            (dashboard.build_about_html,()), (dashboard.build_guide_html,()),
                            (dashboard.build_data_html,([],[])), (dashboard.build_science_html,())]:
            page = build(status, *args)
            self.assertIn('data-freshness', page)
            self.assertIn('assets/community.js', page)
            self.assertIn('age>90*60000', Path('assets/community.js').read_text())
            self.assertNotIn('Normal Conditions — Driveways & Roads Clear', page)

    def test_script_breakout_and_attribute_injection_are_escaped(self):
        status = fixture()
        attack = '</script><script>alert(1)</script>'
        status['forecast_hourly_timeline'][0]['nws_short_forecast'] = attack
        page = dashboard.build_index_html(status, [], [])
        self.assertNotIn(attack, page)
        self.assertIn('\\u003c/script', page)
        notes = '" onmouseover="alert(1)'
        table = dashboard.build_data_html(status, [{'year':'2026','record_count':notes,'raw_notes':'PRIVATE_NOTE_SENTINEL'}], [])
        self.assertNotIn('title="'+notes+'"', table)
        self.assertIn('&quot; onmouseover=&quot;', table)
        self.assertNotIn('PRIVATE_NOTE_SENTINEL',table)

    def test_csp_and_local_runtime_scripts(self):
        page = dashboard.build_index_html(fixture(), [], [])
        self.assertIn('Content-Security-Policy', page)
        self.assertIn('sha256-', page)
        self.assertNotIn('cdn.tailwindcss.com', page)
        self.assertIn('assets/chart.umd.min.js', page)
        self.assertIn('integrity="sha384-', page)

    def test_same_event_one_hour_revision_does_not_duplicate(self):
        status = fixture(1, 4.1)
        peak = datetime.now(timezone.utc)+timedelta(hours=10)
        out = status['forecast_48h_outlook']
        out['peak_hazard_time_local'] = peak.isoformat()
        with patch.object(alerts,'send_ntfy_push',return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status,self.state_file)
            out['peak_hazard_time_local'] = (peak+timedelta(hours=1)).isoformat()
            alerts.evaluate_and_dispatch_alerts(status,self.state_file)
        self.assertEqual(send.call_count,1)

    def test_escalation_survives_timestamp_tolerance(self):
        status = fixture(1,4.1)
        with patch.object(alerts,'send_ntfy_push',return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status,self.state_file)
            status['forecast_48h_outlook']['peak_risk_tier'] = 3
            alerts.evaluate_and_dispatch_alerts(status,self.state_file)
        self.assertEqual(send.call_count,2)

    def test_extreme_observed_stage_escalates_with_flat_forecast(self):
        def flat_forecast(observed_stage):
            status = fixture(observed_stage, 7.2)
            # Keep the unrelated imminent-crest reminder outside its alert window.
            crest = datetime.now(timezone.utc) + timedelta(hours=10)
            status['forecast_48h_outlook']['peak_hazard_time_local'] = crest.isoformat()
            return status

        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(flat_forecast(7.0), self.state_file)
            stale = flat_forecast(8.05)
            stale['current_conditions']['observation_timestamp_local'] = (
                datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
            self.assertFalse(alerts.evaluate_and_dispatch_alerts(stale, self.state_file))
            status = flat_forecast(8.05)
            with patch.object(alerts, 'send_ntfy_push', return_value=False):
                with self.assertRaises(alerts.DeliveryError):
                    alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertNotIn('last_notified_observed_stage', alerts.load_alert_state(self.state_file))
            sent = alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertTrue(sent)
            self.assertEqual(send.call_args.kwargs['priority'], 'urgent')
            self.assertIn('observed at 8.05 ft MLLW', send.call_args.kwargs['message'])
            self.assertFalse(alerts.evaluate_and_dispatch_alerts(status, self.state_file))
            self.assertEqual(send.call_count, 2)
            self.assertTrue(alerts.evaluate_and_dispatch_alerts(flat_forecast(8.5), self.state_file))

    def test_extreme_stage_is_preserved_through_archive_and_dashboard(self):
        status = fixture(9.5, 10.25)
        self.assertEqual(status['current_conditions']['ware_river_stage_mllw_ft'], 9.5)
        self.assertEqual(status['current_conditions']['flood_risk_tier'], 3)
        self.assertEqual(status['forecast_48h_outlook']['peak_forecast_stage_mllw_ft'], 10.25)
        self.assertEqual(status['forecast_48h_outlook']['peak_risk_tier'], 3)

        previous_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
        rows = ingest.aggregate_hourly_observations(
            [{'datetime_utc': previous_hour, 'stage_mllw_ft': 9.5}],
            [], [], [], [], [], [], [], lookback_hours=2)
        archive = Path(self.directory.name) / 'archive.csv'
        ingest.update_archive_observations(archive, rows)
        with archive.open(newline='') as stream:
            self.assertIn('9.5', [row['ware_river_stage_mllw_ft'] for row in csv.DictReader(stream)])

        with patch.object(resident_ui, 'flood_anchor', return_value=(9.5, previous_hour.isoformat())):
            page = dashboard.build_index_html(status, [], status['forecast_hourly_timeline'])
        self.assertIn('9.50 ft', page)
        self.assertIn('10.25 ft', page)
        self.assertIn('highest water since records began', page)
        self.assertIn('At stages above 5.54 ft MLLW', page)

    def test_deescalation_requires_confirmation(self):
        status = fixture(1, 4.5)  # tier 2 event
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            # Hazard eases to tier 1: first sighting only arms, does not notify.
            status['forecast_48h_outlook']['peak_risk_tier'] = 1
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            # Second consecutive evaluation confirms the downgrade.
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 2)
        self.assertIn('downgraded', send.call_args.kwargs['title'])

    def test_reescalation_after_deescalation_alerts(self):
        status = fixture(1, 4.5)
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            status['forecast_48h_outlook']['peak_risk_tier'] = 1
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 2)
            # Back to tier 2 after a confirmed downgrade must alert again.
            state = json.loads(Path(self.state_file).read_text())
            state['last_tier_change_utc'] = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
            atomic_write_json(self.state_file, state)
            status['forecast_48h_outlook']['peak_risk_tier'] = 2
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 3)
        self.assertIn('ESCALATED', send.call_args.kwargs['title'])

    def test_quiet_period_defers_small_escalation(self):
        status = fixture(1, 3.7)  # tier 1 (road dip wet, below action stage)
        self.assertEqual(status['forecast_48h_outlook']['peak_risk_tier'], 1)
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            # Tier 2 within the quiet period: deferred, not sent.
            status['forecast_48h_outlook']['peak_risk_tier'] = 2
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            state = json.loads(Path(self.state_file).read_text())
            self.assertEqual(state['pending_escalation_tier'], 2)
            # After the quiet period expires with hazard still elevated: sent.
            state['last_tier_change_utc'] = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
            atomic_write_json(self.state_file, state)
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 2)

    def test_tier3_bypasses_quiet_period(self):
        status = fixture(1, 4.1)
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            status['forecast_48h_outlook']['peak_risk_tier'] = 3
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 2)

    def test_rapid_rise_warning_fires_once(self):
        status = fixture(3.2, 3.2)
        status['current_conditions']['stage_trend_3h_ft_per_hr'] = 0.8
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            self.assertIn('rising fast', send.call_args.kwargs['title'])
            # Second run: already warned for this rise, no duplicate.
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            # Rise abates: latch resets so a new rise can warn again.
            status['current_conditions']['stage_trend_3h_ft_per_hr'] = 0.1
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            state = json.loads(Path(self.state_file).read_text())
            self.assertFalse(state['rise_alert_active'])

    def test_rapid_rise_does_not_consume_tier_state(self):
        status = fixture(3.2, 3.2)
        status['current_conditions']['stage_trend_3h_ft_per_hr'] = 0.8
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            state = json.loads(Path(self.state_file).read_text())
            self.assertFalse(state['active_event'])
            # A later tier-1 event must still send its advance warning.
            status['forecast_48h_outlook']['peak_risk_tier'] = 1
            status['current_conditions']['stage_trend_3h_ft_per_hr'] = 0.0
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 2)
            self.assertIn('Advisory', send.call_args.kwargs['title'])

    def test_crest_warning_fires_just_past_crest(self):
        status = fixture(1, 4.1)
        with patch.object(alerts, 'send_ntfy_push', return_value=True) as send:
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 1)
            # Peak 6 minutes ago (a cycle was missed): warning must still fire.
            past = datetime.now(alerts.EASTERN_TZ) - timedelta(minutes=6)
            out = status['forecast_48h_outlook']
            out['peak_hazard_time_local'] = past.strftime('%Y-%m-%d %H:%M:%S %Z')
            out['peak_forecast_stage_time_local'] = out['peak_hazard_time_local']
            alerts.evaluate_and_dispatch_alerts(status, self.state_file)
            self.assertEqual(send.call_count, 2)
            self.assertIn('~2 Hours', send.call_args.kwargs['title'])

    def test_failed_delivery_does_not_advance_state(self):
        atomic_write_json(self.state_file, {'active_event':False})
        original = Path(self.state_file).read_text()
        with patch.object(alerts,'send_ntfy_push',return_value=False):
            with self.assertRaises(alerts.DeliveryError):
                alerts.evaluate_and_dispatch_alerts(fixture(1,4.5),self.state_file)
        self.assertEqual(Path(self.state_file).read_text(),original)

    def test_state_write_failure_is_propagated(self):
        with patch.object(alerts,'send_ntfy_push',return_value=True), patch.object(alerts,'atomic_write_json',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                alerts.evaluate_and_dispatch_alerts(fixture(1,4.5),self.state_file)

    def test_corrupt_state_is_not_silently_reset(self):
        Path(self.state_file).write_text('{')
        with self.assertRaises(alerts.DeliveryError):
            alerts.load_alert_state(self.state_file)

    def test_qpf_iso_durations_preserve_volume(self):
        for duration, expected_hours in [('P1D',24),('P1DT6H',30),('PT90M',2)]:
            start = datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)
            payload={'properties':{'quantitativePrecipitation':{'values':[{'validTime':start.isoformat()+'/'+duration,'value':25.4}]}}}
            with patch.object(ingest,'fetch_json',return_value=payload):
                result = ingest.fetch_nws_qpf_map()
            self.assertEqual(len(result),expected_hours)
            self.assertAlmostEqual(sum(result.values()),1.0)

    def test_unknown_qpf_is_not_zero(self):
        with patch.object(ingest,'fetch_json',return_value={'properties':{'quantitativePrecipitation':{'values':[{'validTime':'2026-10-03T00:00:00Z/PT1H','value':None}]}}}):
            self.assertEqual(ingest.fetch_nws_qpf_map(),{})

    def test_archive_repairs_missing_data_without_erasing_good_values(self):
        path=Path(self.directory.name)/'archive.csv'
        stamp=(datetime.now(timezone.utc)-timedelta(hours=2)).strftime('%Y-%m-%d %H:00:00 UTC')
        ingest.update_archive_observations(path,[{'timestamp_utc':stamp,'stage':'','wind':5}])
        ingest.update_archive_observations(path,[{'timestamp_utc':stamp,'stage':4.2,'wind':''}])
        with path.open() as stream:rows=list(csv.DictReader(stream))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['stage'],'4.2')
        self.assertEqual(rows[0]['wind'],'5')

    def test_surge_uses_matching_timestamp(self):
        now=datetime.now(timezone.utc)
        observed=[{'datetime_utc':now,'water_level_ft':4.0}]
        preds=[{'datetime_utc':now,'water_level_ft':3.0},{'datetime_utc':now+timedelta(hours=1),'water_level_ft':2.0}]
        self.assertEqual(ingest.matched_surge(observed,preds),1.0)

    def test_dst_fall_back_offsets_are_distinct(self):
        first=parse_timestamp('2026-11-01 01:30:00 EDT')
        second=parse_timestamp('2026-11-01 01:30:00 EST')
        self.assertEqual((second-first).total_seconds(),3600)

    def test_cli_bulletin_does_not_call_stale_data_normal(self):
        status = fixture()
        status['current_conditions']['observation_timestamp_local'] = '2020-01-01T00:00:00Z'
        tier, bulletin = alerts.format_alert_message(status)
        self.assertEqual(tier, -1)
        self.assertNotIn('GREEN — NO FLOOD', bulletin)
        self.assertIn('UNKNOWN', bulletin)

    def test_api_cache_reuses_last_response_across_query_windows(self):
        base='https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?station=1&product=wind'
        response=MagicMock();response.__enter__.return_value=response
        response.read.return_value=b'{"data": []}'
        with patch.dict(os.environ,{'FLOOD_CACHE_DIR':self.directory.name}):
            with patch.object(ingest.urllib.request,'urlopen',return_value=response):
                ingest.fetch_json(base+'&begin_date=20261001%2000:00&end_date=20261001%2001:00')
            with patch.object(ingest.urllib.request,'urlopen',side_effect=urllib.error.URLError('offline')):
                url=base+'&begin_date=20261002%2000:00&end_date=20261002%2001:00'
                self.assertEqual(ingest.fetch_json(url,max_retries=1),{'data':[]})
                self.assertTrue(ingest.SOURCE_HEALTH[url]['cached'])

    def test_circular_wind_mean_wraps_at_north(self):
        hour=datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)-timedelta(hours=1)
        wind=[{'datetime_utc':hour,'wind_speed_mph':5.0,'wind_dir_deg':d,'wind_gust_mph':5.0} for d in (359,1)]
        rows=ingest.aggregate_hourly_observations([],wind,[],[],[],[],[],[],lookback_hours=2)
        directions=[r['yorktown_wind_dir_deg'] for r in rows if r['yorktown_wind_dir_deg']!='']
        self.assertTrue(directions)
        self.assertTrue(directions[0]<2 or directions[0]>358)

    def test_coops_malformed_record_does_not_kill_feed(self):
        payload = {'data': [
            {'t': '2026-10-10 00:00', 'v': '1.5'},
            {'t': 'not-a-time', 'v': '999.9'},
            {'t': '2026-10-10 01:00', 'v': '1.6'},
        ]}
        with patch.object(ingest, 'fetch_json', return_value=payload):
            rows = ingest.fetch_coops_product('8637689', 'water_level',
                                              datetime.now(timezone.utc) - timedelta(hours=2),
                                              datetime.now(timezone.utc))
        self.assertEqual(len(rows), 2)
        self.assertEqual([r['water_level_ft'] for r in rows], [1.5, 1.6])

    def test_coops_missing_wind_speed_is_not_fabricated_calm(self):
        payload = {'data': [
            {'t': '2026-10-10 00:00', 'd': '180'},
            {'t': '2026-10-10 01:00', 's': '10', 'd': '180', 'g': '15'},
        ]}
        with patch.object(ingest, 'fetch_json', return_value=payload):
            rows = ingest.fetch_coops_product('8637689', 'wind',
                                              datetime.now(timezone.utc) - timedelta(hours=2),
                                              datetime.now(timezone.utc))
        # The speed-less record is dropped, not invented as 0 mph calm.
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]['wind_speed_mph'], 11.51, places=2)

    def test_archive_write_leaves_no_temp_files(self):
        path = Path(self.directory.name) / 'archive.csv'
        stamp = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime('%Y-%m-%d %H:00:00 UTC')
        ingest.update_archive_observations(str(path), [{'timestamp_utc': stamp, 'stage': 4.2}])
        leftovers = [p for p in Path(self.directory.name).iterdir() if p.name.startswith('.pending-')]
        self.assertEqual(leftovers, [])
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['stage'], '4.2')

    def test_verification_failure_does_not_abort_ingest(self):
        now = datetime.now(timezone.utc)
        hour = now.replace(minute=0, second=0, microsecond=0)
        hours = [hour + timedelta(hours=n) for n in range(49)]
        wind = [{'datetime_utc': h, 'wind_speed_mph': 0.0, 'wind_dir_deg': 0.0, 'wind_gust_mph': 0.0} for h in hours]
        def coops(station, product, *args, **kwargs):
            if product == 'wind':
                return wind
            return [{'datetime_utc': h, 'water_level_ft': 1.0} for h in hours]
        original = os.getcwd()
        try:
            os.chdir(self.directory.name)
            with patch.object(sys, 'argv', ['ingest_realtime.py', '--quiet']), \
                 patch.object(ingest, 'fetch_nwps_wrvv2_observed', return_value=[{'datetime_utc': now, 'stage_mllw_ft': 1.0}]), \
                 patch.object(ingest, 'fetch_nwps_wrvv2_forecast', return_value=[{'datetime_utc': h, 'forecast_stage_mllw_ft': 1.0} for h in hours]), \
                 patch.object(ingest, 'fetch_coops_product', side_effect=coops), \
                 patch.object(ingest, 'fetch_nws_hourly_forecast', return_value=wind), \
                 patch.object(ingest, 'fetch_nws_qpf_map', return_value={h: 0.0 for h in hours}), \
                 patch.object(ingest, 'fetch_fort_monroe_observed', return_value=[]), \
                 patch.object(ingest, 'fetch_official_alerts', return_value={'available': False, 'alerts': []}), \
                 patch.object(ingest, 'archive_and_verify', side_effect=RuntimeError('boom')):
                ingest.SOURCE_HEALTH.clear()
                ingest.main()
            status = json.loads(Path('latest_status.json').read_text())
            self.assertTrue(status['live_verification']['degraded'])
            self.assertTrue(Path('forecast_48h.csv').is_file())
        finally:
            os.chdir(original)

    def test_operational_pipeline_end_to_end_without_network_or_push(self):
        now=datetime.now(timezone.utc)
        hour=now.replace(minute=0,second=0,microsecond=0)
        hours=[hour+timedelta(hours=n) for n in range(49)]
        wind=[{'datetime_utc':h,'wind_speed_mph':0.0,'wind_dir_deg':0.0,'wind_gust_mph':0.0} for h in hours]
        def coops(station,product,*args,**kwargs):
            if product=='wind':return wind
            if product=='air_pressure':return [{'datetime_utc':now,'baro_mb':1013.0}]
            if product=='air_temperature':return [{'datetime_utc':now,'air_temp_f':60.0}]
            return [{'datetime_utc':h,'water_level_ft':1.0} for h in hours]
        original=os.getcwd()
        try:
            os.chdir(self.directory.name)
            with patch.object(sys,'argv',['ingest_realtime.py','--quiet']),patch.object(ingest,'fetch_nwps_wrvv2_observed',return_value=[{'datetime_utc':now,'stage_mllw_ft':1.0}]),patch.object(ingest,'fetch_nwps_wrvv2_forecast',return_value=[{'datetime_utc':h,'forecast_stage_mllw_ft':1.0} for h in hours]),patch.object(ingest,'fetch_coops_product',side_effect=coops),patch.object(ingest,'fetch_nws_hourly_forecast',return_value=wind),patch.object(ingest,'fetch_nws_qpf_map',return_value={h:0.0 for h in hours}),patch.object(ingest,'fetch_fort_monroe_observed',return_value=[]),patch.object(ingest,'fetch_official_alerts',return_value={'available':False,'alerts':[]}):
                ingest.SOURCE_HEALTH.clear()
                ingest.main()
            status=json.loads(Path('latest_status.json').read_text())
            self.assertEqual(status['data_quality']['state'],'healthy')
            with patch.object(sys,'argv',['generate_dashboard.py']):dashboard.main()
            self.assertTrue(Path('science.html').is_file())
            self.assertIn('Content-Security-Policy',Path('index.html').read_text())
            with patch.object(sys,'argv',['check_alerts.py','--no-ntfy']),patch.object(alerts,'send_ntfy_push') as send:
                alerts.main()
                send.assert_not_called()
        finally:
            os.chdir(original)


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'NTFY_TOKEN':'secret-test-token','NTFY_SERVER':'https://ntfy.sh'},clear=False)
        self.env.start();self.addCleanup(self.env.stop)

    def test_redirects_are_refused(self):
        with self.assertRaises(alerts.DeliveryError):
            alerts.NoRedirect().redirect_request(None,None,302,'',{},'https://other.test')

    def test_topic_and_https_origin_are_validated(self):
        with self.assertRaises(alerts.DeliveryError): alerts.publisher_config('../evil')
        with patch.dict(os.environ,{'NTFY_SERVER':'http://ntfy.test'}):
            with self.assertRaises(alerts.DeliveryError): alerts.publisher_config('test-topic')

    def test_json_publishing_handles_unicode_without_header_errors(self):
        response=MagicMock();response.status=200;response.__enter__.return_value=response
        with patch.object(alerts.urllib.request,'build_opener') as opener:
            opener.return_value.open.return_value=response
            alerts.send_ntfy_push('test-topic','Flood — warning','Body ☔')
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(json.loads(request.data)['title'],'Flood — warning')
            self.assertIsNone(request.get_header('Authorization'))
            self.assertEqual(opener.return_value.open.call_count,1)
            self.assertEqual(request.full_url,'https://ntfy.sh/')

    def test_transient_delivery_retries(self):
        response=MagicMock();response.status=200;response.__enter__.return_value=response
        with patch.object(alerts.time,'sleep'),patch.object(alerts.urllib.request,'build_opener') as opener:
            opener.return_value.open.side_effect=[urllib.error.URLError('offline'),response]
            self.assertTrue(alerts.send_ntfy_push('test-topic','Title','Body'))
            self.assertEqual(opener.return_value.open.call_count,2)

    def test_dry_run_never_logs_token_or_sends(self):
        output=io.StringIO()
        with contextlib.redirect_stdout(output),patch.object(alerts.urllib.request,'build_opener') as opener:
            alerts.send_ntfy_push('test-topic','Title','Body',dry_run=True)
        opener.assert_not_called()
        self.assertNotIn('secret-test-token',output.getvalue())


class ResidentUxTests(unittest.TestCase):
    """Regression tests for the resident-facing UX improvements."""

    def setUp(self):
        # Keep these render tests independent of the archive updated by CI.
        anchor = patch.object(resident_ui, 'flood_anchor',
                              return_value=(4.11, '2026-10-11 09:30:00 EDT'))
        anchor.start()
        self.addCleanup(anchor.stop)

    def _street_forecast_data(self, page):
        import re
        m = re.search(r'<script type="application/json" id="street-forecast">(.*?)</script>', page, re.S)
        self.assertIsNotNone(m, "street forecast JSON embed missing")
        return json.loads(m.group(1))

    def test_street_picker_forecast_json(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        data = self._street_forecast_data(page)
        self.assertEqual(len(data), 11)
        julian = data.get('Julian Street')
        self.assertIsNotNone(julian)
        self.assertGreater(julian['peak_depth_in'], 0)
        self.assertIsNotNone(julian['first_flood'])
        self.assertIsNotNone(julian['peak_time'])
        self.assertIsNotNone(julian['move_by'])
        self.assertIn('id="street-picker"', page)
        self.assertIn('Will my street flood?', page)

    def test_street_picker_no_flooding(self):
        page = dashboard.build_index_html(fixture(), [], [])
        data = self._street_forecast_data(page)
        for name, info in data.items():
            self.assertEqual(info['peak_depth_in'], 0, name)
            self.assertIsNone(info['first_flood'], name)

    def test_jargon_dict_covers_wrapped_terms(self):
        import re
        js = Path('assets/community.js').read_text()
        m = re.search(r'const JARGON=\{([^}]*)\}', js, re.S)
        self.assertIsNotNone(m, "JARGON dictionary missing from community.js")
        defined = set(re.findall(r"'([^']+)':", m.group(1)))
        for required in ('mllw', 'navd88', 'scenario-range', 'surge-residual',
                         'hydraulic-gradient', 'action-stage', 'crest', 'backwater'):
            self.assertIn(required, defined)
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        wrapped = set(re.findall(r'data-jargon="([^"]+)"', page))
        self.assertTrue(wrapped, "no jargon spans wrapped on the index page")
        self.assertLessEqual(wrapped, defined, f"wrapped terms missing definitions: {wrapped - defined}")

    def test_subscribe_redirects_to_alerts(self):
        html_out = dashboard.build_subscribe_redirect()
        self.assertIn('url=alerts.html', html_out)
        self.assertIn('Continue to mobile alerts setup', html_out)

    def test_story_timeline_removed(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        self.assertNotIn('story-timeline', page)
        self.assertNotIn('How this unfolds', page)

    def test_fridge_card_removed(self):
        page = dashboard.build_index_html(fixture(), [], [])
        self.assertNotIn('fridge-card', page)
        self.assertNotIn('print-fridge', page)

    def test_audio_briefing_embedded(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        self.assertIn('id="audio-briefing-btn"', page)
        self.assertIn('data-script=', page)
        import re
        m = re.search(r'data-script="([^"]+)"', page)
        self.assertIsNotNone(m)
        import html as html_lib
        script = html_lib.unescape(m.group(1))
        self.assertIn('Ware River', script)

    def test_status_dial_present(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        self.assertIn('status-dial', page)
        self.assertIn('Flood status summary', page)
        calm = dashboard.build_index_html(fixture(), [], [])
        self.assertIn('No flooding expected in the next 48 hours.', calm)

    def test_action_checklist_removed(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        self.assertNotIn('action-checklist', page)
        self.assertNotIn('What should I do right now?', page)

    def test_alerts_page_one_tap_signup(self):
        page = dashboard.build_alerts_html(fixture())
        self.assertIn('channel-qr.svg', page)
        self.assertIn('Scan to subscribe', page)
        self.assertIn('Install the ntfy app', page)
        self.assertIn('id="copy-topic"', page)
        self.assertIn('Troubleshooting', page)
        self.assertIn('data-freshness', page)
        self.assertIn('assets/community.js', page)

    def test_flood_anchor_record_breaker(self):
        page = dashboard.build_index_html(fixture(1.0, 5.2), [], [])
        self.assertIn('highest water since records began', page)

    def test_flood_anchor_historical_reference(self):
        page = dashboard.build_index_html(fixture(), [], [])
        self.assertIn('highest on record here was', page)


if __name__=='__main__':
    unittest.main()


class TierCapTests(unittest.TestCase):
    def test_extrapolated_street_depth_cannot_raise_tier_above_one(self):
        import runtime_safety
        evaluation = {"total_compound_depth_in": 0.0, "sectors": {},
                      "streets": {"Low Street": {"depth_in": 13.7}}}
        self.assertEqual(runtime_safety.compound_risk_tier(3.9, evaluation)[0], 1)
        evaluation["total_compound_depth_in"] = 4.49
        self.assertEqual(runtime_safety.compound_risk_tier(4.4, evaluation)[0], 2)
