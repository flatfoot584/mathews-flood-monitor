"""Golden-output safety net for refactoring the page generators.

Renders every public page from frozen fixtures with a pinned clock and compares
SHA-256 hashes. A pure refactor (moving code or templates) must not change a byte.
An intentional content change fails this test; review the change, then run:

    GOLDEN_UPDATE=1 python3 -m unittest tests.test_golden_pages
    GOLDEN_DUMP=/some/dir python3 -m unittest tests.test_golden_pages   # write HTML to diff

Fixtures live in tests/fixtures/golden: one folder per scenario holding a real deployed
status plus its CSVs (calm = Tier 0, Dec 7 2026; nuisance = Tier 1, Ware 4.22 ft, Nov 26 04:10 UTC;
moderate = Tier 2, 4.50 ft, Nov 26 02:46 UTC; peak = Tier 3 record, 7.35 ft, Nov 26 14:48 UTC;
nogauge = 'Unknown (gauge missing or stale)' degraded state, Nov 23 04:06 UTC), and shared snapshots of the model JSON the
pages read. NOTE: safe_template derives the ?v=<hash> asset URLs from the real repo
assets/community.js|css (found via __file__), so editing those files changes every page hash
by design; review, then GOLDEN_UPDATE=1.
"""
import csv
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import generate_dashboard as dashboard
import resident_ui
import runtime_safety

FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'golden'
HASHES = FIXTURES / 'hashes.json'


def frozen_datetime(now):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)
    return Frozen


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


class GoldenPageTests(unittest.TestCase):
    def render(self, scenario, offset):
        base = FIXTURES / scenario
        status = json.loads((base / 'status.json').read_text())
        generated = runtime_safety.parse_timestamp(status['status_generated_at_utc'])
        clock = frozen_datetime(generated + offset)
        original = os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            shutil.copytree(FIXTURES / 'models', Path(directory) / 'models')
            os.chdir(directory)
            try:
                with patch.object(runtime_safety, 'datetime', clock), \
                     patch.object(resident_ui, 'datetime', clock), \
                     patch.object(resident_ui, 'flood_anchor',
                                  return_value=(7.32, '2026-11-26 09:30:00 EST')):
                    obs, fcst = read_csv(base / 'obs.csv'), read_csv(base / 'fcst.csv')
                    summary = read_csv(FIXTURES / 'observer_summary.csv')
                    return {
                        'index': dashboard.build_index_html(status, obs, fcst),
                        'alerts': dashboard.build_alerts_html(status),
                        'about': dashboard.build_about_html(status),
                        'guide': dashboard.build_guide_html(status),
                        'data': dashboard.build_data_html(status, summary, obs),
                        'science': dashboard.build_science_html(status),
                        'subscribe': dashboard.build_subscribe_redirect(),
                    }
            finally:
                os.chdir(original)

    SCENARIOS = ('calm', 'nuisance', 'moderate', 'peak', 'nogauge')   # real deployed statuses

    def scenarios(self):
        out = {}
        for scenario in self.SCENARIOS:
            out[f'{scenario}-fresh'] = self.render(scenario, timedelta(minutes=10))
            out[f'{scenario}-stale'] = self.render(scenario, timedelta(days=2))
        return out

    def test_pages_match_golden_hashes_and_are_deterministic(self):
        first, second = self.scenarios(), self.scenarios()
        self.assertEqual(first, second, 'page rendering must be deterministic under a pinned clock')
        digests = {f'{scenario}/{page}': hashlib.sha256(html.encode()).hexdigest()
                   for scenario, pages in first.items() for page, html in pages.items()}
        dump = os.environ.get('GOLDEN_DUMP')
        if dump:
            for scenario, pages in first.items():
                for page, html in pages.items():
                    target = Path(dump) / scenario / f'{page}.html'
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(html)
        if os.environ.get('GOLDEN_UPDATE'):
            HASHES.write_text(json.dumps(digests, indent=2, sort_keys=True) + '\n')
            self.skipTest('golden hashes rewritten')
        expected = json.loads(HASHES.read_text())
        changed = sorted(k for k in set(expected) | set(digests) if expected.get(k) != digests.get(k))
        self.assertEqual(changed, [], 'rendered pages changed; if intentional run with GOLDEN_UPDATE=1')


if __name__ == '__main__':
    unittest.main()
