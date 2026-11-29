"""Regression tests for cross-trial isolation and candidate overlays."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import context_snapshot as snapshot


class WorkspaceSnapshots(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.knowledge = self.root / 'knowledge'
        self.source = self.root / 'source'
        self.put(self.knowledge, '.gitignore', '/original.txt\n')
        self.put(self.knowledge, 'context/finding.txt', 'shared evidence\n')
        self.put(self.knowledge, 'tools/route.py', 'old route\n')
        self.put(self.source, 'src/main.txt', 'unchanged source\n')
        self.put(self.knowledge, 'tools/context_index.py', f'''
import os
from pathlib import Path
import sys
assert (Path(os.environ['STRATUMKB_SOURCE_ROOT']) / 'src/main.txt').is_file()
for path in {sorted(snapshot.GENERATED)!r}:
    if sys.argv[1] == 'build':
        Path(path).write_text('built index')
    else:
        assert Path(path).read_text() == 'built index'
''')
        for repo in (self.knowledge, self.source):
            subprocess.run(['git', 'init', '-q', '--template='], cwd=repo, check=True)
            subprocess.run(['git', 'add', '.'], cwd=repo, check=True)
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com',
                            'commit', '-qm', 'fixture'], cwd=repo, check=True)

    def put(self, root, name, body):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')
        return path

    def cli(self, *args, success=True):
        result = subprocess.run([sys.executable, snapshot.__file__, *map(os.fspath, args)],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def freeze(self, *args):
        frozen = self.root / 'frozen'
        self.cli('freeze', frozen, '--knowledge', self.knowledge, '--source', self.source, *args)
        return frozen

    def test_candidate_does_not_inherit_trial_findings(self):
        frozen = self.freeze()
        baseline = self.root / 'baseline'
        self.cli('prepare', frozen, baseline)
        initial = snapshot.verify(baseline)
        new_finding = 'context/new-finding.txt'
        self.put(baseline / 'workspace' / snapshot.KNOWLEDGE, new_finding, 'trial-only evidence\n')
        self.assertIn(new_finding, self.cli('verify', baseline, success=False).stderr)

        patch = self.put(self.root, 'route.patch', '''diff --git a/tools/route.py b/tools/route.py
--- a/tools/route.py
+++ b/tools/route.py
@@ -1 +1 @@
-old route
+new route
''')
        candidate = self.root / 'candidate'
        response = self.cli('prepare', frozen, candidate, '--patch', patch,
                            '--allow-change', 'context/finding.txt', success=False)
        self.assertIn('Candidate changes must exactly match', response.stderr)
        self.assertFalse(candidate.exists())
        self.cli('prepare', frozen, candidate, '--patch', patch, '--allow-change', 'tools/route.py')
        revised = snapshot.verify(candidate)
        self.assertEqual(initial['snapshot'], revised['snapshot'])
        self.assertEqual(snapshot.differences(initial['files'], revised['files']),
                         {f'{snapshot.KNOWLEDGE}/tools/route.py'})

    def test_freeze_uses_committed_files_and_declared_ignored_originals(self):
        self.put(self.knowledge, 'context/finding.txt', 'later research\n')
        self.put(self.knowledge, 'untracked.txt', 'later research\n')
        self.put(self.knowledge, 'original.txt', 'ignored original\n')
        frozen = self.freeze('--include-knowledge', 'original.txt')
        files = frozen / 'workspace' / snapshot.KNOWLEDGE
        self.assertEqual((files / 'context/finding.txt').read_text(), 'shared evidence\n')
        self.assertEqual((files / 'original.txt').read_text(), 'ignored original\n')
        self.assertFalse((files / 'untracked.txt').exists())
        self.assertFalse((files / '.git').exists())
        (files / 'original.txt').unlink()
        self.assertIn('original.txt', self.cli('verify', frozen, success=False).stderr)
