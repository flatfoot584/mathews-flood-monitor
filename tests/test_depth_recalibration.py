"""Pins for the December 2026 depth recalibration (10.95/-43.69 -> 12.0/-48.52, onset clamp).

Documents exactly where alert tiers moved versus the previous coefficients, and keeps the three places that quote
the coefficients (zone file, deployable model JSON, evidence file) from drifting apart.
"""
import copy
import json
import unittest
from pathlib import Path

import micro_topography as engine
import runtime_safety
import zones
from zones import Zone

ROOT = Path(__file__).resolve().parent.parent


def previous_zone():
    data = copy.deepcopy(zones.default_zone().data)
    reg = data['model']['benchmark_depth_regression']
    old = reg['previous']
    reg['slope_in_per_ft'], reg['intercept_in'] = old['slope_in_per_ft'], old['intercept_in']
    return Zone(data)


def tier(stage, rain, zone=None):
    evaluation = engine.evaluate_compound_inundation(stage, rain, zone)
    return runtime_safety.compound_risk_tier(stage, evaluation)


def depth(stage, rain=0.0):
    return engine.evaluate_compound_inundation(stage, rain)['tidal_depth_in']


class CoefficientAgreementTests(unittest.TestCase):
    def test_zone_model_json_and_evidence_quote_the_same_coefficients(self):
        zone = zones.default_zone()
        model = json.loads((ROOT / 'models' / 'model_weights_and_thresholds.json').read_text())['stage2_inundation_model']
        evidence = json.loads((ROOT / 'models' / 'scientific_evidence.json').read_text())['model_performance']['stage2_inundation']
        for source in (model, evidence):
            self.assertEqual(source['slope_in_per_ft'], zone.benchmark_slope_in_per_ft)
            self.assertEqual(source['intercept_in'], zone.benchmark_intercept_in)
        self.assertIn(f'{zone.benchmark_slope_in_per_ft:g}', model['formula'])
        self.assertIn(f'{abs(zone.benchmark_intercept_in):g}', evidence['formula'])

    def test_flood_stage_gate_is_unchanged(self):
        self.assertEqual(zones.default_zone().flood_stage_threshold_ft, 3.99)


class DepthBehaviourTests(unittest.TestCase):
    def test_depth_is_never_negative_and_zero_below_onset(self):
        for stage in (3.0, 3.99, 4.00, 4.04):
            self.assertEqual(depth(stage), 0.0, stage)

    def test_depth_is_monotonic_in_stage(self):
        values = [depth(s / 100) for s in range(380, 760, 2)]
        self.assertEqual(values, sorted(values))

    def test_recorded_events_are_reproduced(self):
        # (gauge stage ft MLLW, observed depth in): the record flood and the largest earlier events
        for stage, observed in ((7.35, 40.0), (5.54, 19.0), (5.38, 17.5), (5.27, 15.0), (5.20, 14.5), (5.10, 14.0)):
            self.assertLess(abs(depth(stage) - observed), 2.0, (stage, observed, depth(stage)))
        self.assertLess(abs(depth(7.35) - 40.0), 0.5)


class TierShiftTests(unittest.TestCase):
    """Stage bands where the recalibration moves the alert tier, with no rain and with 1.5 in of rain."""

    def bands(self, rain):
        old, shifted = previous_zone(), []
        previous = None
        for s in range(400, 600):
            stage = 4 + (s - 400) / 200
            new_t, old_t = tier(stage, rain), tier(stage, rain, old)
            if new_t != old_t:
                if previous and previous[0] == (old_t, new_t):
                    previous[2] = stage
                else:
                    previous = [(old_t, new_t), stage, stage]
                    shifted.append(previous)
        return shifted

    def test_tier_shifts_are_confined_to_the_documented_bands(self):
        for rain, allowed in ((0.0, ((4.30, 4.34), (4.66, 4.68))), (1.5, ((4.14, 4.18), (4.47, 4.50)))):
            for _, lo, hi in self.bands(rain):
                self.assertTrue(any(a - 0.02 <= lo and hi <= b + 0.02 for a, b in allowed), (rain, lo, hi))

    def test_clearly_dry_and_clearly_severe_stages_keep_their_tier(self):
        old = previous_zone()
        for stage in (3.5, 3.9, 4.0, 5.0, 5.5, 7.0):
            self.assertEqual(tier(stage, 0.0), tier(stage, 0.0, old), stage)

    def test_tier_never_decreases_as_stage_rises(self):
        for rain in (0.0, 1.5):
            tiers = [tier(s / 100, rain) for s in range(380, 760)]
            self.assertEqual(tiers, sorted(tiers), rain)


if __name__ == '__main__':
    unittest.main()
