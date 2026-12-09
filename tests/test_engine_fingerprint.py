"""Pins micro_topography.evaluate_compound_inundation output (every field and key order) over a dense grid.

The grid covers missing/invalid stages, every 0.01 ft from -1 to 9 ft, the exact invert/threshold
boundaries, and several rainfall values. A pure refactor (such as making the engine data-driven)
must not change the fingerprint. An intentional model change needs review, then:
  ENGINE_FINGERPRINT_UPDATE=1 python3 -m unittest discover -s tests -p test_engine_fingerprint.py
"""
import hashlib
import json
import os
import unittest
from pathlib import Path

import micro_topography

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'engine_fingerprint.json'
RAINS = (0.0, None, 0.25, 1.5, 3.0)


def stages():
    grid = [None, float('nan'), float('inf'), 'bad']
    grid += [round(i / 100, 2) for i in range(-100, 901)]
    boundaries = {3.8, 3.99, 4.0, 4.2}
    for profile in list(micro_topography.COMMUNITY_STREET_PROFILES.values()) + list(micro_topography.SECTOR_PROFILES.values()):
        boundaries.add(profile['invert_mllw_ft'])
    for value in sorted(boundaries):
        grid += [round(value - 0.001, 3), value, round(value + 0.001, 3)]
    return grid


def fingerprint():
    digest = hashlib.sha256()
    count = 0
    for stage in stages():
        for rain in RAINS:
            result = micro_topography.evaluate_compound_inundation(stage, rain)
            digest.update(json.dumps(result, default=repr, allow_nan=True).encode('utf-8'))
            count += 1
    return {'evaluations': count, 'sha256': digest.hexdigest()}


class EngineFingerprintTests(unittest.TestCase):
    def test_engine_output_is_unchanged_over_the_grid(self):
        actual = fingerprint()
        if os.environ.get('ENGINE_FINGERPRINT_UPDATE') == '1':
            FIXTURE.write_text(json.dumps(actual, indent=1) + '\n')
            self.skipTest('engine fingerprint updated')
        expected = json.loads(FIXTURE.read_text())
        self.assertEqual(actual['evaluations'], expected['evaluations'])
        self.assertEqual(actual['sha256'], expected['sha256'],
                         'micro_topography output changed; review, then ENGINE_FINGERPRINT_UPDATE=1')


if __name__ == '__main__':
    unittest.main()
