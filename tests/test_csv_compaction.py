import csv
import json
import tempfile
import unittest
from pathlib import Path

import ingest_realtime as ingest

LEGACY = ("{'Bayshore Avenue': {'name': 'Bayshore Avenue', 'invert_mllw_ft': 3.75, "
          "'depth_in': 36.5, 'status': 'Impassable', 'code': 'RED', 'description': 'long static text'}, "
          "'Julian Street': {'name': 'Julian Street', 'depth_in': 0.0, 'code': 'GREEN'}}")


class CsvCompactionTests(unittest.TestCase):
    def test_legacy_repr_and_dict_reduce_to_depths_only(self):
        expected = {'Bayshore Avenue': 36.5, 'Julian Street': 0.0}
        self.assertEqual(json.loads(ingest.compact_streets(LEGACY)), expected)
        rich = {k: {'depth_in': v, 'description': 'x'} for k, v in expected.items()}
        self.assertEqual(json.loads(ingest.compact_streets(rich)), expected)

    def test_idempotent_and_passthrough(self):
        once = ingest.compact_streets(LEGACY)
        self.assertEqual(ingest.compact_streets(once), once)
        for value in ('', 'not a dict', '{broken', None):
            self.assertEqual(ingest.compact_streets(value), value)

    def test_compact_row_does_not_mutate_input(self):
        row = {'timestamp_utc': 'a', 'community_streets': {'S': {'depth_in': 1.0}}}
        out = ingest.compact_csv_row(row)
        self.assertIsInstance(row['community_streets'], dict)
        self.assertEqual(json.loads(out['community_streets']), {'S': 1.0})

    def test_archive_migrates_legacy_rows_once_and_never_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'archive.csv'
            with path.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, ['timestamp_utc', 'ware_river_stage_mllw_ft', 'community_streets'])
                writer.writeheader()
                writer.writerow({'timestamp_utc': '2026-01-01 00:00:00 UTC', 'ware_river_stage_mllw_ft': '4.5',
                                 'community_streets': LEGACY})
            legacy_size = path.stat().st_size
            ingest.update_archive_observations(str(path), [])
            migrated = path.read_text()
            self.assertLess(path.stat().st_size, legacy_size)
            ingest.update_archive_observations(str(path), [])
            self.assertEqual(path.read_text(), migrated)
            with path.open(newline='') as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['ware_river_stage_mllw_ft'], '4.5')
            self.assertEqual(json.loads(rows[0]['community_streets'])['Bayshore Avenue'], 36.5)


if __name__ == '__main__':
    unittest.main()
