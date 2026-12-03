"""Exercise distributions, isolated workspace selection and external trial toolchains."""

import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import venv
import zipfile

from stratumkb import context_snapshot as snapshot
from stratumkb.context_paths import checkout_environment
from test_support import tool_wheel


REPOSITORY = Path(__file__).resolve().parents[1]


class InstalledRuntimeCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installation = tempfile.TemporaryDirectory(prefix='stratum-installed-')
        cls.environment = Path(cls.installation.name) / 'external environment'
        venv.EnvBuilder(with_pip=True).create(cls.environment)
        cls.python = cls.environment / 'bin/python'
        subprocess.run([str(cls.python), '-I', '-m', 'pip', '--isolated', 'install',
                        '--no-index', '--no-deps', str(tool_wheel())],
                       check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        cls.installation.cleanup()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='stratum-project-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / 'knowledge with spaces'
        (self.root / 'docs').mkdir(parents=True)
        (self.root / 'docs/guide.md').write_text('# Guide\nalpha_unique retry policy\n')
        self.env = checkout_environment(None)

    def cli(self, *arguments, success=True, env=None, cwd=None):
        result = subprocess.run([str(self.python), '-I', '-m', 'stratumkb', *map(str, arguments)],
                                cwd=cwd or self.base, env=env or self.env,
                                text=True, capture_output=True, timeout=90)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

class InstalledRuntime(InstalledRuntimeCase):
    def test_root_precedence_relative_paths_and_workspace_isolation(self):
        self.cli('build', success=False)
        env = {**self.env, 'STRATUMKB_KNOWLEDGE_ROOT': 'relative'}
        self.assertIn('absolute', self.cli('build', env=env, success=False).stderr)
        env['STRATUMKB_KNOWLEDGE_ROOT'] = str(self.base / 'missing')
        self.cli('build', env=env, success=False)
        self.cli('--knowledge-root', self.root.name, 'build', env=env)
        self.cli('--knowledge-root', self.root, 'check')
        env['STRATUMKB_KNOWLEDGE_ROOT'] = str(self.root)
        self.assertIn('docs/guide.md', self.cli('search', 'alpha_unique', env=env).stdout)
        second = self.base / 'other knowledge'
        (second / 'docs').mkdir(parents=True)
        (second / 'docs/guide.md').write_text('# Other\nbeta_unique backoff\n')
        self.cli('--knowledge-root', second, 'build', env=env)
        self.assertIn('No matches', self.cli('--knowledge-root', second, 'search', 'alpha_unique').stdout)
        self.assertIn('alpha_unique', self.cli('--knowledge-root', self.root, 'search', 'alpha_unique').stdout)
        self.assertFalse((self.root / 'tools').exists())
        self.assertFalse((second / '.venv').exists())

    def test_installation_overlap_and_symlink_escapes(self):
        for root in (self.environment, self.environment / 'lib', self.environment.parent):
            self.assertIn('installation', self.cli('--knowledge-root', root, 'features', success=False).stderr)
        self.cli('demo', self.environment / 'forbidden-demo', success=False)
        self.assertFalse((self.environment / 'forbidden-demo').exists())
        alias = self.base / 'alias'
        alias.symlink_to(self.environment, target_is_directory=True)
        self.cli('--knowledge-root', alias, 'build', success=False)
        (self.root / 'context').symlink_to(self.environment, target_is_directory=True)
        self.assertIn('escapes', self.cli('--knowledge-root', self.root, 'build', success=False).stderr)
        (self.root / 'context').unlink()
        env = {**self.env, 'STRATUMKB_SOURCE_ROOT': str(self.environment)}
        self.cli('--knowledge-root', self.root, 'features', env=env, success=False)
        (self.root / 'docs/escape.md').symlink_to(self.environment / 'pyvenv.cfg')
        self.assertIn('escapes', self.cli('--knowledge-root', self.root, 'build', success=False).stderr)

    def test_checkout_unavailable_and_package_unwritable(self):
        package = self.environment / f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages/stratumkb'
        paths = [package, *package.rglob('*')]
        original_modes = {path: path.stat().st_mode & 0o777 for path in paths}
        before = {str(path.relative_to(package)): path.read_bytes() for path in paths if path.is_file()}
        self.addCleanup(lambda: [path.chmod(mode) for path, mode in original_modes.items()])
        for path in reversed(paths):
            path.chmod(0o555 if path.is_dir() else 0o444)
        (self.root / 'tools').mkdir()
        (self.root / 'tools/context_index.py').write_text('raise RuntimeError("vendored tools executed")')
        guard = '''
import pathlib, runpy, sys
forbidden = pathlib.Path(sys.argv.pop(1)).resolve()
def audit(event, args):
    if event == 'open' and isinstance(args[0], (str, bytes)):
        path = pathlib.Path(args[0]).resolve()
        if path == forbidden or forbidden in path.parents:
            raise AssertionError('Development checkout is unavailable: ' + str(path))
sys.addaudithook(audit)
sys.argv = ['stratum', *sys.argv[1:]]
runpy.run_module('stratumkb', run_name='__main__')
'''
        for arguments in (['build'], ['check'], ['search', 'alpha_unique']):
            result = subprocess.run([str(self.python), '-I', '-c', guard, str(REPOSITORY),
                                     '--knowledge-root', str(self.root), *arguments],
                                    cwd=self.base, env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, {str(path.relative_to(package)): path.read_bytes()
                                  for path in package.rglob('*') if path.is_file()})

    def test_sdist_installs_offline_and_distributions_exclude_project_data(self):
        sdist_value = os.environ.get('STRATUM_TEST_SDIST')
        wheelhouse_value = os.environ.get('STRATUM_TEST_BUILD_WHEELS')
        self.assertTrue(sdist_value and wheelhouse_value,
                        'Set STRATUM_TEST_SDIST and STRATUM_TEST_BUILD_WHEELS for offline installation checks')
        sdist = Path(sdist_value).resolve()
        with zipfile.ZipFile(tool_wheel()) as archive:
            self.assertTrue(any(name.endswith('resources/demo/knowledge/docs/retry-policy.md')
                                for name in archive.namelist()))
            self.assertFalse(any('/planning/' in name or '/legacy-tools/' in name
                                 or name.endswith('.sqlite3') for name in archive.namelist()))
        with tarfile.open(sdist) as archive:
            for member in archive.getnames():
                relative = '/'.join(member.split('/')[1:])
                self.assertFalse(relative.startswith(('context/', 'planning/', 'tests/', 'tools/', 'fixtures/')))
                self.assertNotIn('__pycache__', relative)
        environment = self.base / 'source distribution environment'
        venv.EnvBuilder(with_pip=True).create(environment)
        python = environment / 'bin/python'
        result = subprocess.run([str(python), '-I', '-m', 'pip', '--isolated', 'install',
                                 '--no-index', '--find-links', str(Path(wheelhouse_value).resolve()), str(sdist)],
                                cwd=self.base, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        result = subprocess.run([str(environment / 'bin/stratum'), '--version'],
                                cwd=self.base, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('0.1.0', result.stdout)
        demo = self.base / 'installed demo'
        result = subprocess.run([str(python), '-I', '-m', 'stratumkb', 'demo', str(demo)],
                                cwd=self.base, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((demo / 'knowledge/tools').exists())


class PackagedSnapshots(InstalledRuntimeCase):
    def setUp(self):
        super().setUp()
        self.source = self.base / 'source'
        (self.source / 'src').mkdir(parents=True)
        (self.source / 'src/retry.py').write_text('def retry():\n    return 3\n')
        (self.source / 'AGENTS.md').write_text('Use the external Stratum installation.\n')
        (self.source / 'run.sh').write_text('#!/bin/sh\nexit 0\n')
        (self.source / 'run.sh').chmod(0o755)
        (self.root / 'context').mkdir()
        (self.root / 'context/workspace.json').write_text('{"index_paths":["docs","source/src"]}')
        for root in (self.root, self.source):
            subprocess.run(['git', 'init', '-q', '--template='], cwd=root, check=True)
            self.commit(root)

    def commit(self, root):
        subprocess.run(['git', 'add', '.'], cwd=root, check=True)
        subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture'], cwd=root, check=True)

    def freeze(self):
        frozen = self.base / 'frozen'
        self.cli('--knowledge-root', self.root, 'snapshot', 'freeze', frozen,
                 '--source', self.source, '--tool-wheel', tool_wheel())
        self.assertEqual(snapshot.verify(frozen)['schema'], 2)
        return frozen

    def prepare(self, frozen, label, *options, success=True):
        destination = self.base / label
        result = self.cli('snapshot', 'prepare', frozen, destination,
                          '--environment-root', self.base / 'environments', *options, success=success)
        if success:
            self.addCleanup(shutil.rmtree, Path(snapshot.verify(destination)['environment']['path']))
        return destination, result

    def test_captured_wheel_external_environment_and_candidate_selection(self):
        frozen = self.freeze()
        self.cli('snapshot', 'prepare', frozen, self.environment / 'forbidden-trial', success=False)
        self.assertFalse((self.environment / 'forbidden-trial').exists())
        baseline, _ = self.prepare(frozen, 'baseline')
        manifest = snapshot.verify(baseline)
        self.assertEqual(manifest['toolchain']['sha256'], snapshot.wheel_identity(tool_wheel())['sha256'])
        environment = Path(manifest['environment']['path'])
        self.assertFalse(environment.is_relative_to(baseline))
        result = subprocess.run([str(environment / 'bin/stratum'), '--version'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        knowledge = baseline / 'workspace/knowledge'
        self.assertFalse((knowledge / 'tools').exists())
        env = checkout_environment(baseline / 'workspace/source')
        result = subprocess.run([str(environment / 'bin/python'), '-I', '-m', 'stratumkb',
                                 '--knowledge-root', str(knowledge), 'check'],
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        candidate_wheel = self.candidate_wheel()
        candidate, _ = self.prepare(frozen, 'candidate', '--tool-wheel', candidate_wheel)
        revised = snapshot.verify(candidate)
        self.assertNotEqual(revised['toolchain']['sha256'], manifest['toolchain']['sha256'])
        self.assertEqual(revised['toolchain']['version'], '0.1.1')
        result = subprocess.run([str(Path(revised['environment']['path']) / 'bin/stratum'), '--version'],
                                capture_output=True, text=True)
        self.assertIn('0.1.1', result.stdout)
        self.assertEqual(snapshot.differences(manifest['files'], revised['files']), set())
        captured = frozen / snapshot.verify(frozen)['toolchain']['path']
        captured.write_bytes(captured.read_bytes() + b'tamper')
        self.cli('snapshot', 'verify', frozen, success=False)
        self.prepare(frozen, 'tampered', success=False)
        self.assertFalse((self.base / 'tampered').exists())

    def candidate_wheel(self):
        target = self.base / 'stratumkb-0.1.1-py3-none-any.whl'
        with zipfile.ZipFile(tool_wheel()) as source:
            data = {name.replace('stratumkb-0.1.0.dist-info', 'stratumkb-0.1.1.dist-info'): source.read(name)
                    for name in source.namelist() if not name.endswith('/RECORD')}
        for name in data:
            if name.endswith('/METADATA'):
                data[name] = data[name].replace(b'Version: 0.1.0', b'Version: 0.1.1')
            elif name == 'stratumkb/__init__.py':
                data[name] = data[name].replace(b"'0.1.0'", b"'0.1.1'")
        record = 'stratumkb-0.1.1.dist-info/RECORD'
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        for name, raw in data.items():
            encoded = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')
            writer.writerow([name, 'sha256=' + encoded, len(raw)])
        writer.writerow([record, '', ''])
        data[record] = buffer.getvalue().encode()
        with zipfile.ZipFile(target, 'w') as archive:
            for name, raw in data.items():
                archive.writestr(name, raw)
        return target

    def test_source_only_has_no_toolchain_and_preserves_source_modes(self):
        frozen = self.freeze()
        trial = self.base / 'source-only'
        self.cli('snapshot', 'prepare', frozen, trial, '--source-only')
        manifest = snapshot.verify(trial)
        self.assertNotIn('environment', manifest)
        self.assertNotIn('toolchain', manifest)
        self.assertFalse((trial / 'toolchain').exists())
        self.assertFalse((self.base / 'environments').exists())
        self.assertEqual((trial / 'workspace/source/run.sh').stat().st_mode & 0o777, 0o755)
        self.assertEqual((trial / 'workspace/source/AGENTS.md').read_bytes(), (self.source / 'AGENTS.md').read_bytes())
        self.assertEqual(manifest['files'], manifest['retained_source_inventory'])
        for options in (['--features', 'off'], ['--tool-wheel', tool_wheel()],
                        ['--patch', self.base / 'missing'], ['--environment-root', self.base / 'envs']):
            self.cli('snapshot', 'prepare', frozen, self.base / 'rejected',
                     '--source-only', *options, success=False)
            self.assertFalse((self.base / 'rejected').exists())

    def test_failure_cleanup_feature_arms_and_environment_boundaries(self):
        frozen = self.freeze()
        full, _ = self.prepare(frozen, 'full', '--features', 'full')
        off, _ = self.prepare(frozen, 'off', '--features', 'off')
        self.assertEqual(snapshot.differences(snapshot.verify(full)['files'], snapshot.verify(off)['files']),
                         {'knowledge/context/features.json'})
        existing = set((self.base / 'environments').iterdir())
        patch = self.base / 'bad.patch'
        patch.write_text('''diff --git a/context/workspace.json b/context/workspace.json
--- a/context/workspace.json
+++ b/context/workspace.json
@@ -1 +1 @@
-{"index_paths":["docs","source/src"]}
\\ No newline at end of file
+{"index_paths":["missing"]}
''')
        rejected, result = self.prepare(frozen, 'bad', '--patch', patch,
                                        '--allow-change', 'context/workspace.json', success=False)
        self.assertFalse(rejected.exists(), result.stdout + result.stderr)
        self.assertIn('Configured index path is missing', result.stderr)
        self.assertEqual(set((self.base / 'environments').iterdir()), existing)
        destination = self.base / 'nested-env'
        self.cli('snapshot', 'prepare', frozen, destination,
                 '--environment-root', destination / 'environment', success=False)
        self.assertFalse(destination.exists())
        (full / 'workspace/knowledge/context/features.json').write_text('{}')
        self.cli('snapshot', 'verify', full, success=False)


if __name__ == '__main__':
    unittest.main()
