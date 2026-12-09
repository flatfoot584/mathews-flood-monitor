"""Exploratory Gwynn's Island pilot: screening only, never a depth, unknown never means dry, isolated from alerts."""
import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import micro_topography
import pilot_zone
import zones
from pages import pilot as pilot_page

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
ZONE = zones.load_zone(pilot_zone.ZONE_PATH)
GEOMETRY = json.loads((ROOT / 'zones' / 'gwynns-island.geometry.json').read_text())


def series(*pairs):
    return [(NOW + timedelta(hours=h), s) for h, s in pairs]


def depth_like_keys(node, path='$'):
    if isinstance(node, dict):
        for key, value in node.items():
            if 'depth' in key.lower():
                yield f'{path}.{key}'
            yield from depth_like_keys(value, f'{path}.{key}')
    elif isinstance(node, list):
        for item in node:
            yield from depth_like_keys(item, path)


class ZoneTests(unittest.TestCase):
    def test_zone_is_screening_and_geometry_matches(self):
        self.assertEqual(ZONE.zone_id, 'gwynns-island')
        self.assertFalse(ZONE.calibrated)
        self.assertEqual(sorted(GEOMETRY['streets']), sorted(ZONE.streets))
        self.assertTrue(all(GEOMETRY['streets'][name] for name in ZONE.streets))

    def test_engine_never_returns_a_depth_for_this_zone(self):
        for tenth in range(0, 100):
            result = micro_topography.evaluate_compound_inundation(tenth / 10, 2.0, ZONE)
            self.assertIsNone(result['total_compound_depth_in'])
            self.assertEqual(result['vehicle_passability_code'], 'SCREENING')
            for street in result['streets'].values():
                self.assertIsNone(street['depth_in'])

    def test_missing_stage_is_unknown_not_dry(self):
        result = micro_topography.evaluate_compound_inundation(None, 0.0, ZONE)
        self.assertEqual(result['vehicle_passability_code'], 'UNKNOWN')

    def test_datum_offset_is_the_checked_value(self):
        self.assertAlmostEqual(ZONE.datum_offset_navd88_minus_mllw_ft, -1.10)


class StatusTests(unittest.TestCase):
    def test_flags_follow_the_water_level_and_no_depth_appears(self):
        low = pilot_zone.build_status(ZONE, series((-1, 1.0)), series((1, 1.0), (5, 5.25)), '2026-12-09T06:00:00Z', NOW)
        self.assertEqual(low['observation']['roads_reached'], 0)
        self.assertEqual(low['forecast']['peak']['stage_mllw_ft'], 5.25)
        self.assertEqual(low['forecast']['peak']['roads_reached'], 27)
        self.assertEqual(low['forecast']['hours_at_or_above_nws_minor'], 1)
        self.assertEqual(list(depth_like_keys(low)), [])

    def test_roads_listed_lowest_first_with_both_datums(self):
        status = pilot_zone.build_status(ZONE, [], [], None, NOW)
        levels = [r['reached_at_mllw_ft'] for r in status['roads']]
        self.assertEqual(levels, sorted(levels))
        self.assertEqual(len(status['roads']), len(ZONE.streets))
        for road in status['roads']:
            self.assertAlmostEqual(road['reached_at_navd88_ft'], road['reached_at_mllw_ft'] - 1.10, places=2)

    def test_missing_data_is_reported_as_unavailable_not_as_zero_roads(self):
        status = pilot_zone.build_status(ZONE, [], [], None, NOW)
        self.assertFalse(status['observation']['available'])
        self.assertFalse(status['forecast']['available'])
        self.assertNotIn('roads_reached', status['observation'])
        self.assertNotIn('peak', status['forecast'])

    def test_forecast_hours_outside_the_next_48_hours_are_dropped(self):
        fc = series((-30, 2.0), (-0.5, 2.0), (10, 3.2), (47, 3.0), (60, 6.0))
        status = pilot_zone.build_status(ZONE, [], fc, 'x', NOW)
        times = [h['time_utc'] for h in status['forecast']['hours']]
        self.assertEqual(len(times), 3)
        self.assertEqual(status['forecast']['peak']['stage_mllw_ft'], 3.2)

    def test_bad_values_are_ignored(self):
        payload = {'data': [{'validTime': '2026-12-09T10:00:00Z', 'primary': -999}, {'validTime': 'bad', 'primary': 2},
                            {'validTime': '2026-12-09T11:00:00Z', 'primary': None},
                            {'validTime': '2026-12-09T12:00:00Z', 'primary': 1.5}]}
        self.assertEqual(len(pilot_zone._series(payload)), 1)


class ArchiveTests(unittest.TestCase):
    def test_new_issue_is_archived_once_and_never_duplicated(self):
        fc = series((1, 1.0), (2, 1.2))
        rows, added, _ = pilot_zone.update_archive([], fc, '2026-12-09T06:00:00Z', [], NOW)
        self.assertEqual(added, 2)
        again, added2, _ = pilot_zone.update_archive(rows, fc, '2026-12-09T06:00:00Z', [], NOW + timedelta(minutes=30))
        self.assertEqual((added2, len(again)), (0, 2))
        newer, added3, _ = pilot_zone.update_archive(again, fc, '2026-12-09T18:00:00Z', [], NOW + timedelta(hours=6))
        self.assertEqual((added3, len(newer)), (2, 4))

    def test_observation_is_filled_only_after_the_valid_time_has_passed(self):
        fc = series((-2, 1.0), (3, 1.0))
        observed = series((-2, 0.8), (3, 1.4))
        rows, _, filled = pilot_zone.update_archive([], fc, '2026-12-09T06:00:00Z', observed, NOW)
        self.assertEqual(filled, 1)
        past, future = rows
        self.assertEqual(past['observed_stage_mllw_ft'], '0.80')
        self.assertEqual(future['observed_stage_mllw_ft'], '')

    def test_far_apart_observation_is_not_used(self):
        rows, _, filled = pilot_zone.update_archive([], series((-2, 1.0)), '2026-12-09T06:00:00Z', series((-1, 0.8)), NOW)
        self.assertEqual(filled, 0)

    def test_write_and_read_round_trip(self):
        import tempfile
        rows, _, _ = pilot_zone.update_archive([], series((1, 1.0)), '2026-12-09T06:00:00Z', [], NOW)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'a.csv'
            pilot_zone.write_archive(path, rows)
            self.assertEqual(pilot_zone.read_archive(path), [{k: str(v) for k, v in row.items()} for row in rows])
            self.assertEqual([p.name for p in Path(directory).iterdir()], ['a.csv'])


class EstimateTests(unittest.TestCase):
    def test_estimate_is_gauge_level_minus_lowest_dip_at_12_inches_per_foot(self):
        self.assertEqual(pilot_zone.water_above_low_point_in(5.0, 4.0), 12.0)
        self.assertEqual(pilot_zone.water_above_low_point_in(4.25, 4.0), 3.0)
        self.assertEqual(pilot_zone.water_above_low_point_in(3.0, 4.0), 0.0)

    def test_only_reached_roads_get_an_estimate_deepest_first(self):
        rows = pilot_zone.road_estimates(ZONE, 3.0)
        self.assertEqual(len(rows), len(pilot_zone.evaluate(ZONE, 3.0)))
        self.assertTrue(all(r['water_above_low_point_in'] >= 0 for r in rows))
        values = [r['water_above_low_point_in'] for r in rows]
        self.assertEqual(values, sorted(values, reverse=True))
        for row in rows:
            self.assertGreaterEqual(3.0, ZONE.streets[row['name']]['invert_mllw_ft'])

    def test_no_estimate_when_nothing_is_reached_or_data_is_missing(self):
        self.assertEqual(pilot_zone.road_estimates(ZONE, 0.5), [])
        status = pilot_zone.build_status(ZONE, [], [], None, NOW)
        self.assertNotIn('road_estimates', status['observation'])
        self.assertNotIn('hours', status['forecast'])

    def test_status_states_the_method_and_the_plus_minus(self):
        status = pilot_zone.build_status(ZONE, series((-1, 5.25)), series((1, 5.25)), 'x', NOW)
        self.assertEqual(status['estimate']['inches_per_foot'], 12.0)
        self.assertGreaterEqual(status['estimate']['plus_minus_in'], 7.0)
        self.assertIn('lowest dip', status['estimate']['applies_to'])
        self.assertEqual(status['forecast']['hours'][0]['deepest_estimate_in'],
                         status['forecast']['peak']['road_estimates'][0]['water_above_low_point_in'])

    def test_estimate_does_not_leak_into_the_engine_or_blackwater(self):
        for tenth in range(0, 100):
            result = micro_topography.evaluate_compound_inundation(tenth / 10, 1.0, ZONE)
            self.assertIsNone(result['total_compound_depth_in'])
        for name in ('micro_topography.py', 'check_alerts.py', 'runtime_safety.py'):
            self.assertNotIn('water_above_low_point', (ROOT / name).read_text(), name)

    def test_page_script_uses_the_status_constants_not_its_own(self):
        js = pilot_page.PILOT_JS
        self.assertIn('P.estimate.inches_per_foot', js)
        self.assertIn('P.estimate.plus_minus_in', js)
        self.assertIn('Math.max(0, (level - invert) * PER_FT)', js)


class FetchTests(unittest.TestCase):
    def test_fetch_uses_the_gauge_endpoints_and_survives_outage(self):
        with patch.object(pilot_zone.ingest, 'fetch_json', return_value=None) as fetch:
            observed, forecast, issued, _ = pilot_zone.fetch_gauge()
        self.assertEqual((observed, forecast, issued), ([], [], None))
        urls = [call.args[0] for call in fetch.call_args_list]
        self.assertTrue(all('/gauges/WCKV2/stageflow/' in url for url in urls))


class PageTests(unittest.TestCase):
    def render(self, status):
        return pilot_page.build_pilot_html(status, GEOMETRY)

    def test_page_carries_the_exploratory_warnings(self):
        page = self.render(pilot_zone.build_status(ZONE, series((-1, 1.0)), series((1, 1.0)), 'x', NOW))
        for text in ('EXPLORATORY', 'Not verified. Not an alert. Rough estimates only.', 'not</strong> confirmed dry',
                     'Never drive through floodwater', 'lowest dip only', 'community research project with no warranty',
                     'Content-Security-Policy'):
            self.assertIn(text, page)
        self.assertNotIn('noindex', page)  # intentionally discoverable, with the warnings above

    def test_page_data_has_no_modeled_depth_and_says_the_estimate_is_rough(self):
        status = pilot_zone.build_status(ZONE, series((-1, 5.3)), series((1, 5.3)), 'x', NOW)
        page = self.render(status)
        data = json.loads(re.search(r'<script id="pilot-data"[^>]*>(.*?)</script>', page, re.S).group(1))
        self.assertEqual(list(depth_like_keys(data)), [])
        self.assertIn('Rough geometric estimate only', page)
        self.assertIn('Nothing here to check it against yet', page)

    def test_page_renders_when_pilot_data_is_missing(self):
        page = pilot_page.build_pilot_html(None, GEOMETRY)
        data = json.loads(re.search(r'<script id="pilot-data"[^>]*>(.*?)</script>', page, re.S).group(1))
        self.assertFalse(data['observation']['available'])
        self.assertFalse(data['forecast']['available'])

    def test_data_cannot_break_out_of_the_script_tag(self):
        status = pilot_zone.build_status(ZONE, [], [], None, NOW)
        status['community_name'] = '</script><script>alert(1)</script>'
        page = self.render(status)
        self.assertNotIn('</script><script>alert(1)', page)

    def test_page_script_is_inlined_once(self):
        page = self.render(pilot_zone.build_status(ZONE, [], [], None, NOW))
        self.assertEqual(page.count(pilot_page.PILOT_JS), 1)
        self.assertNotIn('__JS__', page)


class IsolationTests(unittest.TestCase):
    def test_alerting_and_ingest_do_not_import_the_pilot(self):
        for name in ('check_alerts.py', 'ingest_realtime.py', 'runtime_safety.py', 'forecast_verification.py', 'pipeline_health.py'):
            source = (ROOT / name).read_text()
            self.assertNotIn('pilot_zone', source, name)
            self.assertNotIn('gwynns', source.lower(), name)

    def test_workflow_runs_the_pilot_as_an_optional_step_before_the_portal(self):
        workflow = (ROOT / '.github/workflows/update_flood_monitor.yml').read_text()
        step = re.search(r"- name: Exploratory Gwynn's Island.*?\n(?=      - name:)", workflow, re.S).group(0)
        self.assertIn('continue-on-error: true', step)
        self.assertIn('python3 pilot_zone.py', step)
        self.assertLess(workflow.index('pilot_zone.py'), workflow.index('python3 generate_dashboard.py'))
        self.assertIn('pilot_forecast_archive.csv', workflow.split('git add', 1)[1].split('\n', 1)[0])
        self.assertNotIn('pilot_gwynns_island.json', workflow.split('git add', 1)[1].split('\n', 1)[0])

    def test_publication_allowlist_includes_exactly_the_pilot_files(self):
        import publish_site
        for name in ('gwynns_island.html', 'pilot_gwynns_island.json', 'pilot_forecast_archive.csv', 'assets/gwynns-island-terrain.png'):
            self.assertIn(name, publish_site.PUBLIC_FILES)
        self.assertTrue((ROOT / 'assets' / 'gwynns-island-terrain.png').is_file())


if __name__ == '__main__':
    unittest.main()
