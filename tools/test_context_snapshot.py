"""Regression tests for cross-trial isolation and candidate overlays."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import context_snapshot as snapshot
import context_features as features
import context_paths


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
        for module in (features, context_paths):
            self.put(self.knowledge, 'tools/' + Path(module.__file__).name,
                     Path(module.__file__).read_text())
        self.put(self.knowledge, 'tools/context_index.py', f'''
import os
from pathlib import Path
import sys
import json
import context_features
if sys.argv[1] == 'features':
    print(json.dumps(context_features.inspect(Path.cwd())))
    sys.exit(0)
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

    def test_prepare_legacy_layout_with_old_and_current_profile_tools(self):
        self.put(self.source, 'projects/fixture.txt', 'mod source\n')
        subprocess.run(['git', 'add', '.'], cwd=self.source, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com',
                        'commit', '-qm', 'mod fixture'], cwd=self.source, check=True)
        # This frozen index CLI predates feature inspection.
        (self.knowledge / 'tools/context_features.py').unlink()
        old_paths = '''
import os
from pathlib import Path
def legacy_profile():
    profile = os.environ.get('STRATUMKB_PROFILE')
    if profile is not None:
        if profile not in {'engineering', 'stalker2'}:
            raise ValueError('unsupported profile')
        return profile == 'stalker2'
    return 'STRATUMKB_SOURCE_ROOT' not in os.environ and 'STALKER2_MODS_ROOT' in os.environ
def mod_root(knowledge_root):
    return Path(os.environ['STALKER2_MODS_ROOT'])
'''
        current_paths = (Path(snapshot.__file__).parent / 'context_paths.py').read_text()
        self.put(self.knowledge, 'tools/context_index.py', f'''
from pathlib import Path
import sys
from context_paths import legacy_profile, mod_root
assert legacy_profile()
assert (mod_root(Path.cwd()) / 'projects/fixture.txt').is_file()
for path in {sorted(snapshot.LEGACY_GENERATED)!r}:
    if sys.argv[1] == 'build':
        Path(path).write_text('built index')
    else:
        assert Path(path).read_text() == 'built index'
''')
        for label, paths in (('old', old_paths), ('current', current_paths)):
            with self.subTest(version=label):
                self.put(self.knowledge, 'tools/context_paths.py', paths)
                subprocess.run(['git', 'add', '.'], cwd=self.knowledge, check=True)
                subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com',
                                'commit', '-qm', label], cwd=self.knowledge, check=True)
                frozen, trial = self.root / f'frozen-{label}', self.root / f'trial-{label}'
                self.cli('freeze', frozen, '--knowledge', self.knowledge, '--mods', self.source)
                self.cli('prepare', frozen, trial)
                self.cli('verify', trial)

    def test_feature_arms_are_reproducible_and_keep_evidence_identical(self):
        frozen = self.freeze()
        arms = [self.root / name for name in ('full', 'off', 'repeat')]
        for arm, selection in zip(arms, ('full', 'off', 'off')):
            self.cli('prepare', frozen, arm, '--features', selection)
        full, off, repeat = map(snapshot.verify, arms)
        self.assertEqual(off, repeat)
        self.assertEqual(snapshot.differences(full['files'], off['files']),
                         {'knowledge/context/features.json'})
        self.assertEqual(full['feature_changes'], [])
        self.assertEqual(off['features']['selection'], 'off')
        policy = arms[1] / 'workspace/knowledge/context/features.json'
        policy.write_text('{}')
        self.assertIn('features.json', self.cli('verify', arms[1], success=False).stderr)

    def test_inherited_policy_custom_override_reserved_patch_and_old_manifest(self):
        policy = self.put(self.knowledge, 'context/features.json',
                          json.dumps({'schema_version': 1, 'switches': {'knowledge': False}}))
        subprocess.run(['git', 'add', '.'], cwd=self.knowledge, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.com',
                        'commit', '-qm', 'policy'], cwd=self.knowledge, check=True)
        frozen = self.freeze()
        trial = self.root / 'inherited'
        self.cli('prepare', frozen, trial)
        inherited = snapshot.verify(trial)
        resolved = json.loads((trial / 'workspace/knowledge/context/features.json').read_text())
        self.assertFalse(resolved['switches']['knowledge'])
        self.assertEqual(inherited['features']['selection'], 'snapshot')
        custom = self.put(self.root, 'custom.json',
                          json.dumps({'schema_version': 1, 'switches': {'domain': False}}))
        candidate = self.root / 'custom'
        self.cli('prepare', frozen, candidate, '--features', custom)
        resolved = json.loads((candidate / 'workspace/knowledge/context/features.json').read_text())
        self.assertTrue(resolved['switches']['knowledge'])
        self.assertFalse(resolved['switches']['domain'])
        response = self.cli('prepare', frozen, self.root / 'bad', '--patch', custom,
                            '--allow-change', 'context/features.json', success=False)
        self.assertIn('reserved', response.stderr)
        # Original schema-1 snapshots have no feature metadata and still verify.
        old = snapshot.verify(frozen)
        self.assertNotIn('features', old)
        self.assertEqual(old['kind'], 'snapshot')


    def test_legacy_trial_manifest_without_feature_fields_still_verifies(self):
        frozen = self.freeze()
        trial = self.root / 'legacy'
        self.cli('prepare', frozen, trial)
        manifest = snapshot.verify(trial)
        manifest.pop('features')
        manifest.pop('id')
        path = 'knowledge/context/features.json'
        manifest['files'].pop(path)
        (trial / 'workspace' / path).unlink()
        manifest['id'] = snapshot.digest(manifest)
        (trial / snapshot.MANIFEST).write_text(json.dumps(manifest))
        self.assertEqual(snapshot.verify(trial), manifest)


    def test_nonfull_policy_rejects_tools_without_policy_support(self):
        frozen = self.freeze()
        (frozen / 'workspace/knowledge/tools/context_features.py').unlink()
        old = json.loads((frozen / snapshot.MANIFEST).read_text())
        fields = {key: value for key, value in old.items() if key not in ('id', 'files', 'schema')}
        snapshot.write_manifest(frozen, fields)
        response = self.cli('prepare', frozen, self.root / 'unsupported', '--features', 'off', success=False)
        self.assertIn('do not support feature policies', response.stderr)
