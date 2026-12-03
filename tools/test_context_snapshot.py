"""Regression tests for cross-trial isolation and candidate overlays."""

import json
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
import json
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

    def test_source_only_preserves_generic_and_legacy_sources(self):
        instructions = self.put(self.source, 'AGENTS.md', 'Use ../knowledge/context/ for evidence.\n')
        executable = self.put(self.source, 'run.sh', '#!/bin/sh\nexit 0\n')
        executable.chmod(0o755)
        subprocess.run(['git', 'add', '.'], cwd=self.source, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com',
                        'commit', '-qm', 'source instructions and mode'], cwd=self.source, check=True)
        # These knowledge-only files must neither be copied nor executed.
        self.put(self.knowledge, 'tools/context_index.py', 'raise RuntimeError("must not run")\n')
        self.put(self.knowledge, 'context/reference.sqlite3', 'inherited generated data')
        self.put(self.knowledge, 'policy.json', '{}')
        subprocess.run(['git', 'add', '.'], cwd=self.knowledge, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com',
                        'commit', '-qm', 'poison knowledge tools'], cwd=self.knowledge, check=True)
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                frozen = self.root / ('legacy-frozen' if legacy else 'generic-frozen')
                self.cli('freeze', frozen, '--knowledge', self.knowledge,
                         '--mods' if legacy else '--source', self.source)
                trial = self.root / ('legacy-trial' if legacy else 'generic-trial')
                self.cli('prepare', frozen, trial, '--source-only')
                manifest = snapshot.verify(trial)
                source_name = snapshot.LEGACY_LAYOUT[1] if legacy else snapshot.SOURCE
                knowledge_name = snapshot.LEGACY_LAYOUT[0] if legacy else snapshot.KNOWLEDGE
                expected = {path: entry for path, entry in snapshot.verify(frozen)['files'].items()
                            if path.startswith(source_name + '/')}
                self.assertEqual(manifest['files'], expected)
                self.assertEqual(manifest['retained_source_inventory'], expected)
                self.assertEqual(manifest['baseline_mode'], 'source-only')
                self.assertEqual(manifest['snapshot'], snapshot.verify(frozen)['id'])
                self.assertEqual(manifest['omitted_knowledge_checkout'], knowledge_name)
                self.assertEqual(list((trial / 'workspace').iterdir()), [trial / 'workspace' / source_name])
                retained = trial / 'workspace' / source_name
                self.assertEqual((retained / 'AGENTS.md').read_bytes(), instructions.read_bytes())
                self.assertEqual((retained / 'run.sh').stat().st_mode & 0o777, 0o755)
                self.cli('verify', trial)
                (retained / 'run.sh').chmod(0o644)
                self.cli('verify', trial, success=False)
                (retained / 'run.sh').chmod(0o755)
                (retained / 'src/main.txt').write_text('changed')
                self.cli('verify', trial, success=False)

    def test_source_only_rejects_incompatible_inputs_atomically(self):
        frozen = self.freeze()
        knowledge_only = self.root / 'knowledge-only'
        self.cli('freeze', knowledge_only, '--knowledge', self.knowledge)
        for number, (input_path, options, diagnostic) in enumerate((
                (knowledge_only, [], 'separate source checkout'),
                (frozen, ['--patch', self.root / 'missing.patch'], 'rejects'),
                (frozen, ['--allow-change', 'tools/route.py'], 'rejects'),
                (frozen, ['--patch', self.root / 'missing.patch',
                          '--allow-change', 'tools/route.py'], 'rejects'))):
            destination = self.root / f'rejected-{number}'
            result = self.cli('prepare', input_path, destination, '--source-only', *options, success=False)
            self.assertIn(diagnostic, result.stderr)
            self.assertFalse(destination.exists())
        destination = self.root / 'existing'
        destination.mkdir()
        self.put(destination, 'keep', 'keep')
        self.cli('prepare', frozen, destination, '--source-only', success=False)
        self.assertEqual((destination / 'keep').read_text(), 'keep')
        self.cli('prepare', frozen, frozen / 'nested', '--source-only', success=False)
        self.assertFalse((frozen / 'nested').exists())
        self.put(frozen / 'workspace' / snapshot.KNOWLEDGE, 'context/finding.txt', 'tampered')
        self.cli('prepare', frozen, self.root / 'tampered', '--source-only', success=False)
        self.assertFalse((self.root / 'tampered').exists())

    def test_source_only_manifest_mode_validation(self):
        frozen = self.freeze()
        trial = self.root / 'trial'
        self.cli('prepare', frozen, trial, '--source-only')
        original = snapshot.verify(trial)
        for field, value in (('baseline_mode', 'full-workspace'),
                             ('baseline_mode', 'unknown'),
                             ('omitted_knowledge_checkout', 'wrong'),
                             ('retained_source_inventory', {}),
                             ('kind', 'snapshot'),
                             ('feature_changes', ['tools/route.py'])):
            manifest = {**original, field: value}
            manifest['id'] = snapshot.digest({k: v for k, v in manifest.items() if k != 'id'})
            (trial / snapshot.MANIFEST).write_text(json.dumps(manifest))
            self.cli('verify', trial, success=False)
        manifest = {k: v for k, v in original.items() if k != 'baseline_mode'}
        manifest['id'] = snapshot.digest({k: v for k, v in manifest.items() if k != 'id'})
        (trial / snapshot.MANIFEST).write_text(json.dumps(manifest))
        self.cli('verify', trial, success=False)
