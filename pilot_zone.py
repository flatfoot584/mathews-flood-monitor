#!/usr/bin/env python3
"""Exploratory screening pilot for Gwynn's Island / Hudgins (NWS gauge WCKV2).

Optional and isolated: this script never touches latest_status.json, alerts or the Blackwater forecast.
It writes pilot_gwynns_island.json (regenerated each run, published) and appends to pilot_forecast_archive.csv
(persistent: the only record of what NWS forecast for this gauge and when, so its accuracy can be scored later).

The zone is a "screening" zone: terrain only. The engine (micro_topography) reports which roads a water level could
reach and never a depth, and that gate is unchanged. On the owner's request (Dec 9, 2026) this page ALSO shows a rough
geometric estimate, computed here and nowhere else: the water-level height above each road's lowest dip, with a stated
+/- range. It is not the Blackwater depth model, it is unverified, and tests pin its limits. A missing value is
"unknown", never "dry".
"""
import argparse
import csv
import os
import tempfile
from datetime import datetime, timedelta, timezone

import ingest_realtime as ingest
import micro_topography
import zones
from runtime_safety import atomic_write_json, finite_number

ZONE_PATH = zones.ZONES_DIR / 'gwynns-island.json'
GAUGE = 'WCKV2'
GAUGE_NAME = 'Piankatank River above Wharf Creek near Hudgins, VA'
BASE_URL = f'https://api.water.noaa.gov/nwps/v1/gauges/{GAUGE}/stageflow'
# Official NWS stages for this gauge (ft MLLW), from the NWPS gauge metadata.
THRESHOLDS = {'action': 2.5, 'minor': 3.0, 'moderate': 3.5, 'major': 4.0}
ARCHIVE_FIELDS = ['gauge', 'issued_at_utc', 'fetched_at_utc', 'valid_time_utc', 'lead_hours',
                  'forecast_stage_mllw_ft', 'observed_stage_mllw_ft', 'verified_at_utc']
FORECAST_WINDOW_HOURS = 48
# Geometric estimate: gauge level minus the road's lowest dip, 12 in per ft. Error comes from lidar (0.34-0.57 ft at
# 95%) plus the datum offset (confirmed to 0.03 ft); the +/- ignores that water levels differ between places
# (about 1.6 ft between nearby gauges on Nov 26, 2026), which is why the page also says it is unverified.
ESTIMATE = {'method': 'gauge water level minus the road\'s lowest dip', 'inches_per_foot': 12.0, 'plus_minus_in': 7.0,
            'applies_to': 'the lowest dip of each road only; other parts of the road may be shallower or dry'}
OBS_MATCH_MINUTES = 10
VERIFY_AFTER_MINUTES = 30


def _parse(value):
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None


def _series(payload):
    """NWPS stageflow payload -> sorted [(datetime, stage_ft)] with bad values dropped."""
    out = []
    for item in (payload or {}).get('data', []):
        when, stage = _parse(item.get('validTime')), item.get('primary')
        if when is None or stage in (None, -999) or not finite_number(stage):
            continue
        out.append((when, float(stage)))
    return sorted(out)


def fetch_gauge():
    """Return (observed, forecast, issued_at, health). Values may be empty; callers must treat that as unknown."""
    observed_url, forecast_url = f'{BASE_URL}/observed', f'{BASE_URL}/forecast'
    observed_payload = ingest.fetch_json(observed_url)
    forecast_payload = ingest.fetch_json(forecast_url)
    health = {url: ingest.SOURCE_HEALTH.get(url, {'available': False}) for url in (observed_url, forecast_url)}
    return _series(observed_payload), _series(forecast_payload), (forecast_payload or {}).get('issuedTime'), health


def evaluate(zone, stage_mllw_ft):
    """Screening evaluation at one water level. Returns the names of roads the level could reach."""
    result = micro_topography.evaluate_compound_inundation(stage_mllw_ft, 0.0, zone)
    return sorted((name for name, info in result['streets'].items() if info.get('likely_affected')),
                  key=lambda name: zone.streets[name]['invert_mllw_ft'])


def water_above_low_point_in(stage_mllw_ft, invert_mllw_ft):
    """Rough height of the gauge water level above a road's lowest dip, in inches (never negative)."""
    return round(max(0.0, (stage_mllw_ft - invert_mllw_ft) * ESTIMATE['inches_per_foot']), 1)


def road_estimates(zone, stage_mllw_ft):
    """Roads the level could reach, deepest estimate first: [{'name', 'water_above_low_point_in'}]."""
    rows = [{'name': name, 'water_above_low_point_in': water_above_low_point_in(stage_mllw_ft, zone.streets[name]['invert_mllw_ft'])}
            for name in evaluate(zone, stage_mllw_ft)]
    return sorted(rows, key=lambda row: -row['water_above_low_point_in'])


def build_status(zone, observed, forecast, issued_at, now, health=None):
    """Pure: build the public pilot status. No network, no depth values anywhere."""
    offset = zone.datum_offset_navd88_minus_mllw_ft
    roads = sorted(({'name': name, 'reached_at_mllw_ft': info['invert_mllw_ft'],
                     'reached_at_navd88_ft': round(info['invert_mllw_ft'] + offset, 2)}
                    for name, info in zone.streets.items()), key=lambda r: r['reached_at_mllw_ft'])
    status = {
        'schema_version': 1, 'zone_id': zone.zone_id, 'community_name': zone.community_name,
        'calibration_status': zone.calibration_status, 'exploratory': True,
        'generated_at_utc': now.isoformat(),
        'gauge': {'id': GAUGE, 'name': GAUGE_NAME, 'datum_offset_navd88_minus_mllw_ft': offset},
        'thresholds_mllw_ft': THRESHOLDS, 'estimate': ESTIMATE, 'roads': roads,
        'observation': {'available': False}, 'forecast': {'available': False},
        'source_health': health or {},
    }
    if observed:
        when, stage = observed[-1]
        reached = evaluate(zone, stage)
        status['observation'] = {'available': True, 'time_utc': when.isoformat(), 'stage_mllw_ft': round(stage, 2),
                                 'stage_navd88_ft': round(stage + offset, 2), 'roads_reached': len(reached),
                                 'roads_reached_names': reached, 'road_estimates': road_estimates(zone, stage)}
    horizon = now + timedelta(hours=FORECAST_WINDOW_HOURS)
    hours = [(w, s) for w, s in forecast if now - timedelta(hours=1) <= w <= horizon]
    if hours:
        rows = []
        for w, s in hours:
            estimates = road_estimates(zone, s)
            rows.append({'time_utc': w.isoformat(), 'stage_mllw_ft': round(s, 2), 'roads_reached': len(estimates),
                         'deepest_estimate_in': estimates[0]['water_above_low_point_in'] if estimates else 0.0})
        peak_when, peak_stage = max(hours, key=lambda item: item[1])
        status['forecast'] = {
            'available': True, 'issued_at_utc': issued_at, 'hours': rows,
            'peak': {'time_utc': peak_when.isoformat(), 'stage_mllw_ft': round(peak_stage, 2),
                     'roads_reached': len(evaluate(zone, peak_stage)), 'roads_reached_names': evaluate(zone, peak_stage),
                     'road_estimates': road_estimates(zone, peak_stage)},
            'hours_at_or_above_nws_minor': sum(1 for _, s in hours if s >= THRESHOLDS['minor']),
            'verified_for_this_gauge': False,
        }
    return status


def read_archive(path):
    try:
        with open(path, newline='', encoding='utf-8') as stream:
            return list(csv.DictReader(stream))
    except FileNotFoundError:
        return []


def update_archive(rows, forecast, issued_at, observed, now):
    """Pure: return (rows, added, filled). New issues are appended once; past hours get the later observation."""
    rows = [dict(row) for row in rows]
    issued = _parse(issued_at)
    added = filled = 0
    if issued is not None and forecast:
        known = {(row['issued_at_utc'], row['valid_time_utc']) for row in rows}
        for when, stage in forecast:
            key = (issued_at, when.isoformat())
            if key in known:
                continue
            rows.append({'gauge': GAUGE, 'issued_at_utc': issued_at, 'fetched_at_utc': now.isoformat(),
                         'valid_time_utc': when.isoformat(), 'lead_hours': round((when - issued).total_seconds() / 3600, 1),
                         'forecast_stage_mllw_ft': round(stage, 2), 'observed_stage_mllw_ft': '', 'verified_at_utc': ''})
            added += 1
    for row in rows:
        if row.get('observed_stage_mllw_ft') not in ('', None):
            continue
        valid = _parse(row['valid_time_utc'])
        if valid is None or now - valid < timedelta(minutes=VERIFY_AFTER_MINUTES):
            continue
        nearby = [(abs((when - valid).total_seconds()), stage) for when, stage in observed
                  if abs((when - valid).total_seconds()) <= OBS_MATCH_MINUTES * 60]
        if nearby:
            row['observed_stage_mllw_ft'] = f'{min(nearby)[1]:.2f}'
            row['verified_at_utc'] = now.isoformat()
            filled += 1
    return rows, added, filled


def write_archive(path, rows):
    directory = os.path.dirname(os.path.abspath(path))
    fd, temporary = tempfile.mkstemp(prefix='.pending-', dir=directory)
    try:
        with os.fdopen(fd, 'w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=ARCHIVE_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Exploratory Gwynn\'s Island screening pilot (optional).')
    parser.add_argument('--json-out', default='pilot_gwynns_island.json')
    parser.add_argument('--archive-out', default='pilot_forecast_archive.csv')
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    zone = zones.load_zone(ZONE_PATH)
    observed, forecast, issued_at, health = fetch_gauge()
    status = build_status(zone, observed, forecast, issued_at, now, health)
    atomic_write_json(args.json_out, status)
    print(f"[pilot] {GAUGE}: {len(observed)} observed, {len(forecast)} forecast values; "
          f"observation {'available' if status['observation']['available'] else 'UNAVAILABLE'}, "
          f"forecast {'available' if status['forecast']['available'] else 'UNAVAILABLE'}")
    # Archive only what was actually published by NWS; never invent or backfill forecasts.
    rows, added, filled = update_archive(read_archive(args.archive_out), forecast, issued_at, observed, now)
    if added or filled or not os.path.exists(args.archive_out):
        write_archive(args.archive_out, rows)
    print(f'[pilot] archive: +{added} forecast rows, {filled} verified, {len(rows)} total')


if __name__ == '__main__':
    main()
