"""Static checks that catch typos before deploy: every tracked .py file must parse and pass pyflakes.

Blocking: defect classes (undefined names, undefined exports, bad redefinitions, misuse of `is`
with literals, malformed format strings, ...). Everything pyflakes can report is blocking EXCEPT
the cosmetic classes listed in NON_BLOCKING, which this codebase intentionally has (re-exports in
pages/ and generate_dashboard.py, scratch locals). A new pyflakes message class therefore blocks
by default. CI installs the hash-pinned pyflakes from requirements-dev.txt; without it this test
is skipped locally.
"""
import ast
import subprocess
import unittest
from pathlib import Path

try:
    from pyflakes import checker, messages
except ImportError:  # pragma: no cover - exercised only where pyflakes is absent
    checker = messages = None

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', 'private', '_site', '__pycache__', '.wrangler', '.cache'}


def python_files():
    try:
        out = subprocess.run(['git', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        files = [ROOT / line for line in out.splitlines() if line]
        if files:
            return sorted(files)
    except (OSError, subprocess.CalledProcessError):
        pass
    return sorted(p for p in ROOT.rglob('*.py') if not SKIP_DIRS & set(p.relative_to(ROOT).parts))


def non_blocking_classes():
    names = ('UnusedImport', 'UnusedVariable', 'UnusedAnnotation', 'FStringMissingPlaceholders')
    return tuple(getattr(messages, n) for n in names if hasattr(messages, n))


class StaticCheckTests(unittest.TestCase):
    def test_every_python_file_parses(self):
        files = python_files()
        self.assertGreater(len(files), 20)
        for path in files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                ast.parse(path.read_text(encoding='utf-8'), filename=str(path))

    @unittest.skipIf(checker is None, 'pyflakes not installed (CI installs requirements-dev.txt)')
    def test_no_blocking_pyflakes_findings(self):
        problems = []
        for path in python_files():
            source = path.read_text(encoding='utf-8')
            tree = ast.parse(source, filename=str(path))
            for message in checker.Checker(tree, filename=str(path.relative_to(ROOT))).messages:
                if not isinstance(message, non_blocking_classes()):
                    problems.append(f'{message.filename}:{message.lineno}: {message.message % message.message_args}')
        self.assertEqual(problems, [], 'pyflakes found defects:\n' + '\n'.join(problems))

    @unittest.skipIf(checker is None, 'pyflakes not installed (CI installs requirements-dev.txt)')
    def test_the_gate_detects_an_undefined_name(self):
        tree = ast.parse('def f():\n    return missing_name\n')
        found = [m for m in checker.Checker(tree, filename='probe.py').messages
                 if not isinstance(m, non_blocking_classes())]
        self.assertEqual(len(found), 1)
        self.assertIn('undefined name', found[0].message % found[0].message_args)


if __name__ == '__main__':
    unittest.main()
