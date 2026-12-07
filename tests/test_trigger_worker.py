import re
import unittest
from pathlib import Path


class TriggerWorkerTests(unittest.TestCase):
    def test_worker_targets_existing_workflows_and_matching_crons(self):
        worker = Path('ops/trigger-worker/worker.js').read_text()
        config = Path('ops/trigger-worker/wrangler.toml').read_text()
        files = set(re.findall(r"'([\w.-]+\.yml)'", worker))
        self.assertTrue(files)
        for name in files:
            self.assertTrue((Path('.github/workflows') / name).is_file(), name)
        job_crons = set(re.findall(r"'([^']+ \* \* \*)':", worker))
        config_crons = set(re.findall(r'"([^"]+ \* \* \*)"', config))
        self.assertEqual(job_crons, config_crons)

    def test_worker_never_embeds_a_token(self):
        for path in Path('ops/trigger-worker').iterdir():
            if not path.is_file():  # e.g. wrangler's local .wrangler/ cache
                continue
            self.assertNotRegex(path.read_text(), r'gh[pous]_[A-Za-z0-9]{20,}|github_pat_')


if __name__ == '__main__':
    unittest.main()
