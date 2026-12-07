import re
import shutil
import subprocess
import unittest
from pathlib import Path


class TriggerWorkerTests(unittest.TestCase):
    def test_worker_targets_existing_workflows_and_matching_crons(self):
        worker = Path('ops/trigger-worker/worker.js').read_text()
        config = Path('ops/trigger-worker/wrangler.toml').read_text()
        files = set(re.findall(r"workflow: '([\w.-]+\.yml)'", worker))
        self.assertTrue(files)
        for name in files:
            self.assertTrue((Path('.github/workflows') / name).is_file(), name)
        job_crons = set(re.findall(r"'([^']+ \* \* \*)': \{", worker))
        config_crons = set(re.findall(r'"([^"]+ \* \* \*)"', config))
        self.assertEqual(job_crons, config_crons)

    def test_only_the_worker_triggers_updates_and_health_keeps_its_backup_schedule(self):
        update = Path('.github/workflows/update_flood_monitor.yml').read_text()
        health = Path('.github/workflows/pipeline_health.yml').read_text()
        self.assertNotRegex(update, r'(?m)^\s*schedule:', 'update workflow must be triggered by the Worker only')
        self.assertIn('workflow_dispatch:', update)
        self.assertRegex(health, r'(?m)^\s*schedule:')   # independent backup watchdog

    def test_worker_never_embeds_a_token(self):
        for path in Path('ops/trigger-worker').iterdir():
            if not path.is_file():  # e.g. wrangler's local .wrangler/ cache
                continue
            self.assertNotRegex(path.read_text(), r'gh[pous]_[A-Za-z0-9]{20,}|github_pat_')

    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_cadence_logic_unit_tests_pass(self):
        result = subprocess.run(['node', '--test', 'ops/trigger-worker/cadence.test.mjs'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
