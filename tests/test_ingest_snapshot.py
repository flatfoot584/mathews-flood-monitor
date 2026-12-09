"""Pins the ingest pipeline's complete output for a recorded input (refactor safety net).

A pure refactor of ingest_realtime must not change any hash. An intentional change to its output
needs review, then:  INGEST_SNAPSHOT_UPDATE=1 python3 -m unittest discover -s tests -p test_ingest_snapshot.py
Set INGEST_SNAPSHOT_DUMP=<dir> to write the replayed outputs there for diffing.

Hashes are kept per Python minor version: Python 3.12 changed sum() of floats to compensated
summation, which shifts borderline roundings in the two hourly CSVs. Production and CI run 3.11,
which is always enforced; other versions are checked only if a baseline for them is recorded.
Update mode records the baseline for the running version only.
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import unittest
import unittest.mock
from pathlib import Path

import ingest_replay

HASHES = Path(__file__).resolve().parent / 'fixtures' / 'ingest' / 'hashes.json'


class IngestSnapshotTests(unittest.TestCase):
    def test_replayed_pipeline_output_is_unchanged(self):
        with contextlib.redirect_stderr(io.StringIO()):
            outputs = ingest_replay.run_replay()
        dump = os.environ.get('INGEST_SNAPSHOT_DUMP')
        if dump:
            for name, data in outputs.items():
                target = Path(dump) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        actual = {name: hashlib.sha256(data).hexdigest() for name, data in outputs.items()}
        version = f'{sys.version_info.major}.{sys.version_info.minor}'
        recorded = json.loads(HASHES.read_text()) if HASHES.exists() else {}
        if os.environ.get('INGEST_SNAPSHOT_UPDATE') == '1':
            recorded[version] = actual
            HASHES.write_text(json.dumps(recorded, indent=1, sort_keys=True) + '\n')
            self.skipTest(f'ingest snapshot hashes updated for Python {version}')
        if version not in recorded:
            self.skipTest(f'no ingest snapshot recorded for Python {version} (CI runs 3.11)')
        expected = recorded[version]
        self.assertEqual(sorted(actual), sorted(expected))
        for name in sorted(expected):
            self.assertEqual(actual[name], expected[name],
                             f'{name} changed on Python {version}; dump with INGEST_SNAPSHOT_DUMP=<dir> and diff')

    def test_ambient_workflow_environment_does_not_leak_into_the_replay(self):
        """The update workflow sets NTFY_ALERTS_ENABLED=true; the replay must not depend on it."""
        with unittest.mock.patch.dict(os.environ, {'NTFY_ALERTS_ENABLED': 'true'}), \
                contextlib.redirect_stderr(io.StringIO()):
            outputs = ingest_replay.run_replay()
        self.assertIs(json.loads(outputs['latest_status.json'])['alerting_enabled'], False)

    def test_replay_exercises_real_data(self):
        with contextlib.redirect_stderr(io.StringIO()):
            outputs = ingest_replay.run_replay()
        status = json.loads(outputs['latest_status.json'])
        self.assertEqual(status['current_conditions']['ware_river_stage_mllw_ft'], 2.87)
        self.assertGreaterEqual(len(status['forecast_hourly_timeline']), 40)
        self.assertGreaterEqual(len(status['source_health']), 15)
        self.assertGreater(outputs['archive_hourly_observations.csv'].count(b'\n'), 31)  # seeded 30 + new rows


if __name__ == '__main__':
    unittest.main()
