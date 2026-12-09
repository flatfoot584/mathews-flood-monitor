"""Page scripts live in pages/js/*.js and are spliced inline; they must stay valid JavaScript."""
import shutil
import subprocess
import unittest
from pathlib import Path

import generate_dashboard as dashboard
from pages import index as index_page

JS_DIR = Path(__file__).resolve().parent.parent / 'pages' / 'js'


class InlineJsTests(unittest.TestCase):
    def test_script_files_exist(self):
        self.assertTrue(list(JS_DIR.glob('*.js')), 'pages/js/*.js is missing')

    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_scripts_parse(self):
        for path in sorted(JS_DIR.glob('*.js')):
            result = subprocess.run(['node', '--check', str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f'{path.name}: {result.stderr}')

    def test_index_page_inlines_the_script_exactly_once(self):
        status = {'current_conditions': {}, 'status_generated_at_utc': '2026-01-01 00:00:00 UTC'}
        page = dashboard.build_index_html(status, [], [])
        self.assertEqual(page.count(index_page.INDEX_JS), 1)
        self.assertNotIn('{INDEX_JS}', page)


if __name__ == '__main__':
    unittest.main()
