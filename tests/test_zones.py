"""Zone data model: validation, single source of truth, and the 'never a depth for an uncalibrated zone' rule."""
import copy
import json
import unittest
from pathlib import Path

import generate_dashboard as dashboard
import micro_topography
from ingestion import physics
import zones
from zones import Zone, ZoneError

GOLDEN_STATUS = Path(__file__).resolve().parent / 'fixtures' / 'golden' / 'calm' / 'status.json'


def zone_data():
    return copy.deepcopy(zones.default_zone().data)


def make_zone(mutate=None):
    data = zone_data()
    if mutate:
        mutate(data)
    return Zone(data)


def depth_values(node, path='$'):
    """Yield (path, value) for every depth-like numeric field anywhere in an engine result."""
    if isinstance(node, dict):
        for key, value in node.items():
            here = f'{path}.{key}'
            if 'depth' in key and isinstance(value, (int, float)) and not isinstance(value, bool):
                yield here, value
            yield from depth_values(value, here)


class ZoneFileTests(unittest.TestCase):
    def test_default_zone_is_the_calibrated_blackwater_zone(self):
        zone = zones.default_zone()
        self.assertEqual(zone.calibration_status, 'calibrated')
        self.assertEqual(len(zone.streets), 11)
        self.assertEqual(list(zone.sectors), ['ditches', 'road_apron', 'main_driveway', 'yard_lawn', 'garage_foundation'])
        self.assertEqual(sorted(zone.route_sector_keys), ['main_driveway', 'road_apron'])

    def test_calibrated_zone_declares_how_little_it_is_validated(self):
        evidence = zones.default_zone().data['calibration']['evidence']
        self.assertGreater(evidence['depth_observations'], 100)
        self.assertIn('leave-one-event-out', evidence['validation'].lower())
        self.assertIn('one location', evidence['validation'].lower())

    def test_engine_and_ingest_share_the_zone_values(self):
        zone = zones.default_zone()
        self.assertIs(micro_topography.COMMUNITY_STREET_PROFILES, zone.streets)
        self.assertIs(micro_topography.SECTOR_PROFILES, zone.sectors)
        self.assertEqual(micro_topography.DATUM_OFFSET_NAVD88_MLLW, zone.datum_offset_navd88_minus_mllw_ft)
        self.assertEqual(physics.DATUM_OFFSET_NAVD88_MLLW, zone.datum_offset_navd88_minus_mllw_ft)
        self.assertEqual(physics.FLOOD_STAGE_THRESHOLD, zone.flood_stage_threshold_ft)
        self.assertEqual(physics.STAGE_TO_DEPTH_SLOPE, zone.benchmark_slope_in_per_ft)
        self.assertEqual(physics.STAGE_TO_DEPTH_INTERCEPT, zone.benchmark_intercept_in)

    def test_static_page_prose_matches_the_zone_numbers(self):
        """Pages quote the datum offset and depth regression as prose; changing the zone must prompt a prose update."""
        status = json.loads(GOLDEN_STATUS.read_text())
        zone = zones.default_zone()
        guide, science = dashboard.build_guide_html(status), dashboard.build_science_html(status)
        self.assertIn(f'{abs(zone.datum_offset_navd88_minus_mllw_ft):.2f}', guide)
        self.assertIn(f'{abs(zone.datum_offset_navd88_minus_mllw_ft):.2f}', science)
        self.assertIn(f'{zone.benchmark_slope_in_per_ft:g}', science)
        self.assertIn(f'{abs(zone.benchmark_intercept_in):g}', science)


class ZoneValidationTests(unittest.TestCase):
    def assertRejected(self, mutate, fragment):
        with self.assertRaises(ZoneError) as caught:
            make_zone(mutate)
        self.assertIn(fragment, str(caught.exception))

    def test_unmodified_copy_is_valid(self):
        self.assertEqual(make_zone().zone_id, zones.default_zone().zone_id)

    def test_missing_and_malformed_pieces_are_rejected(self):
        self.assertRejected(lambda d: d.pop('streets'), "missing required key 'streets'")
        self.assertRejected(lambda d: d.update(schema_version=2), 'unsupported schema_version')
        self.assertRejected(lambda d: d['calibration'].update(status='validated'), 'not one of')
        self.assertRejected(lambda d: d['calibration'].pop('evidence'), "missing required key 'evidence'")
        self.assertRejected(lambda d: d['model'].pop('benchmark_depth_regression'), 'required for a calibrated zone')
        self.assertRejected(lambda d: d['model']['backwater'].update(onset_ft=4.3), 'onset_ft must be below full_ft')
        self.assertRejected(lambda d: d['model']['passability_depth_in'].update(yellow_below=9), 'yellow_below < orange_below')
        self.assertRejected(lambda d: d['water_reference'].update(datum_offset_navd88_minus_mllw_ft=float('nan')), 'finite number')
        self.assertRejected(lambda d: d['water_reference'].update(datum_offset_navd88_minus_mllw_ft='-1.64'), 'finite number')

    def test_inconsistent_elevations_are_rejected(self):
        street = 'Bayshore Avenue'
        self.assertRejected(lambda d: d['streets'][street].update(invert_navd88_ft=2.50), 'disagrees with invert_mllw_ft + datum offset')
        self.assertRejected(lambda d: d['streets'][street].update(invert_mllw_ft=9.0, invert_navd88_ft=7.36), 'above high_mllw_ft')
        self.assertRejected(lambda d: d['sectors']['yard_lawn'].update(invert_mllw_ft=3.0), 'lowest to highest')
        self.assertRejected(lambda d: d['sectors']['ditches'].update(bank_mllw_ft=3.0), 'invert_mllw_ft must be below bank_mllw_ft')

    def test_sector_behavior_must_match_sectors(self):
        self.assertRejected(lambda d: d['sector_behavior'].pop('yard_lawn'), 'exactly the sectors')
        def no_routes(d):
            for item in d['sector_behavior'].values():
                item['route'] = False
        self.assertRejected(no_routes, 'at least one sector must be a route sector')

    def test_load_zone_reports_the_file_name(self):
        with self.assertRaises(ZoneError) as caught:
            zones.load_zone(Path(__file__).parent / 'does_not_exist.json')
        self.assertIn('does_not_exist.json', str(caught.exception))


class ZoneEngineTests(unittest.TestCase):
    def screening_zone(self, keep_coefficients=True):
        def mutate(data):
            data['calibration'] = {'status': 'screening'}
            if not keep_coefficients:
                data['model'].pop('benchmark_depth_regression')
        return make_zone(mutate)

    def test_screening_zone_never_reports_a_depth_at_any_stage(self):
        for keep in (True, False):
            zone = self.screening_zone(keep_coefficients=keep)
            for stage in (2.0, 3.99, 4.4, 5.5, 7.35, 9.0):
                result = micro_topography.evaluate_compound_inundation(stage, 3.0, zone=zone)
                numeric = list(depth_values(result))
                self.assertEqual(numeric, [], f'depth leaked for screening zone at {stage} ft: {numeric}')
                self.assertEqual(result['vehicle_passability_code'], 'SCREENING')
                self.assertIsNone(result['total_compound_depth_in'])

    def test_screening_zone_flags_streets_by_terrain_only(self):
        zone = self.screening_zone()
        result = micro_topography.evaluate_compound_inundation(3.80, zone=zone)
        self.assertTrue(result['streets']['River Road (at Daniel Ave)']['likely_affected'])    # invert 3.59
        self.assertTrue(result['streets']['Bayshore Avenue']['likely_affected'])               # invert 3.75
        self.assertFalse(result['streets']['Bunny Rabbit Lane']['likely_affected'])            # invert 4.45
        self.assertEqual(result['streets']['Bunny Rabbit Lane']['status'], 'SCREENING — NOT CALIBRATED')
        self.assertIn('Do not infer that unmarked roads are dry', result['vehicle_passability_desc'])

    def test_screening_zone_with_missing_stage_stays_unknown_not_dry(self):
        result = micro_topography.evaluate_compound_inundation(None, zone=self.screening_zone())
        self.assertEqual(result['vehicle_passability_code'], 'UNKNOWN')
        self.assertIn('Do not infer that roads are dry', result['vehicle_passability_desc'])

    def test_engine_really_uses_the_zone_it_is_given(self):
        def mutate(data):
            data['water_reference']['datum_offset_navd88_minus_mllw_ft'] = -1.0
            for street in data['streets'].values():
                street['invert_navd88_ft'] = round(street['invert_mllw_ft'] - 1.0, 2)
            data['model']['surface_depth_slope_in_per_ft'] = 20.0
        zone = make_zone(mutate)
        base = micro_topography.evaluate_compound_inundation(4.5)
        other = micro_topography.evaluate_compound_inundation(4.5, zone=zone)
        self.assertEqual(other['stage_navd88_ft'], 3.5)
        self.assertNotEqual(other['stage_navd88_ft'], base['stage_navd88_ft'])
        self.assertGreater(other['streets']['Bayshore Avenue']['depth_in'], base['streets']['Bayshore Avenue']['depth_in'])
        self.assertEqual(other['sectors']['ditches']['invert_navd88_ft'], round(3.99 - 1.0, 2))
        for key in base['sectors']:  # sector depths must follow the zone's slope too, not just streets
            if base['sectors'][key]['depth_in'] > 0:
                self.assertGreater(other['sectors'][key]['depth_in'], base['sectors'][key]['depth_in'], key)
        self.assertGreater(other['sectors']['main_driveway']['depth_in'], 0)

    def test_default_zone_is_used_when_none_is_passed(self):
        self.assertEqual(micro_topography.evaluate_compound_inundation(4.6),
                         micro_topography.evaluate_compound_inundation(4.6, zone=zones.default_zone()))


if __name__ == '__main__':
    unittest.main()
