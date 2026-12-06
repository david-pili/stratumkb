"""CWD-independent root resolution and CLI dispatch regression tests."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from stratumkb.context_paths import (
    KNOWLEDGE_ROOT_VARIABLE,
    MOD_ROOT_VARIABLE,
    PROFILE_VARIABLE,
    SOURCE_ROOT_VARIABLE,
    checkout_environment,
    knowledge_root,
    mod_root,
    outside_installation,
    source_root,
    workspace_path,
)


REPOSITORY = Path(__file__).resolve().parents[1]
SRC_PATH = str(REPOSITORY / 'src')


def sha256_bytes(data):
    """Return lowercase SHA-256 hex digest for raw bytes."""
    return hashlib.sha256(data).hexdigest()


def build_minimal_wheel(target):
    """Create a minimal dependency-free stratumkb wheel for standalone snapshot tests."""
    metadata = b'Metadata-Version: 2.1\nName: stratumkb\nVersion: 0.1.0\n'
    init = b"__version__ = '0.1.0'\n"
    with zipfile.ZipFile(target, 'w') as archive:
        archive.writestr('stratumkb/__init__.py', init)
        archive.writestr('stratumkb-0.1.0.dist-info/METADATA', metadata)
        archive.writestr('stratumkb-0.1.0.dist-info/RECORD', '')
    return target


class PathResolutionCwdTests(unittest.TestCase):
    """Verify context_paths functions never leak Path.cwd() into absolute/env resolution."""

    def setUp(self):
        self.original_cwd = Path.cwd()
        self.addCleanup(os.chdir, self.original_cwd)
        temporary = tempfile.TemporaryDirectory(prefix='stratum-paths-cwd-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.unrelated = self.base / 'unrelated_cwd'
        self.unrelated.mkdir()
        self.knowledge = self.base / 'knowledge'
        (self.knowledge / 'docs').mkdir(parents=True)
        (self.knowledge / 'docs/guide.md').write_text('# Guide\nContent.\n', encoding='utf-8')
        self.source = self.base / 'source'
        (self.source / 'src').mkdir(parents=True)
        (self.source / 'src/app.py').write_text('def cwd_helper():\n    return 1\n', encoding='utf-8')
        self.mods = self.base / 'mods'
        (self.mods / 'projects/ModA').mkdir(parents=True)
        (self.mods / 'projects/ModA/init.lua').write_text('function init() end\n', encoding='utf-8')

    def test_absolute_roots_and_workspace_paths_ignore_cwd(self):
        env = checkout_environment(self.source)
        env[KNOWLEDGE_ROOT_VARIABLE] = str(self.knowledge)
        with patch.dict(os.environ, env, clear=True):
            for cwd in (self.unrelated, self.source, self.knowledge):
                os.chdir(cwd)
                self.assertEqual(knowledge_root(), self.knowledge)
                self.assertEqual(source_root(self.knowledge), self.source)
                self.assertEqual(workspace_path(self.knowledge, 'docs/guide.md'),
                                 self.knowledge / 'docs/guide.md')
                self.assertEqual(workspace_path(self.knowledge, 'source/src/app.py'),
                                 self.source / 'src/app.py')

        legacy_env = checkout_environment(self.mods, legacy=True)
        legacy_env[KNOWLEDGE_ROOT_VARIABLE] = str(self.knowledge)
        with patch.dict(os.environ, legacy_env, clear=True):
            for cwd in (self.unrelated, self.mods, self.knowledge):
                os.chdir(cwd)
                self.assertEqual(knowledge_root(), self.knowledge)
                self.assertEqual(mod_root(self.knowledge), self.mods)
                self.assertEqual(workspace_path(self.knowledge, 'projects/ModA/init.lua'),
                                 self.mods / 'projects/ModA/init.lua')

    def test_rejects_empty_strings_and_relative_env_roots_regardless_of_cwd(self):
        (self.unrelated / 'knowledge').mkdir()
        os.chdir(self.unrelated)
        with self.assertRaises(ValueError):
            outside_installation('')
        with self.assertRaises(ValueError):
            knowledge_root('')
        # Even when a matching relative directory exists in CWD, relative env vars must fail.
        env = checkout_environment(self.source)
        env[KNOWLEDGE_ROOT_VARIABLE] = 'knowledge'
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ValueError, 'absolute path'):
                knowledge_root()

        # Relative STRATUMKB_SOURCE_ROOT / UNREAL_ENGINE_MODS_ROOT must fail deterministically.
        (self.unrelated / 'rel_source').mkdir()
        bad_source_env = {PROFILE_VARIABLE: 'engineering', SOURCE_ROOT_VARIABLE: 'rel_source'}
        with patch.dict(os.environ, bad_source_env, clear=True):
            with self.assertRaisesRegex(ValueError, SOURCE_ROOT_VARIABLE):
                knowledge_root(self.knowledge)

        (self.unrelated / 'rel_mods/projects').mkdir(parents=True)
        bad_mod_env = {PROFILE_VARIABLE: 'unreal-engine', MOD_ROOT_VARIABLE: 'rel_mods'}
        with patch.dict(os.environ, bad_mod_env, clear=True):
            with self.assertRaisesRegex(ValueError, MOD_ROOT_VARIABLE):
                knowledge_root(self.knowledge)

    def test_explicit_relative_cli_path_resolves_against_cwd(self):
        env = checkout_environment(self.source)
        os.chdir(self.base)
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(knowledge_root(Path('knowledge')), self.knowledge)
            self.assertEqual(knowledge_root('knowledge'), self.knowledge)


class CliCwdDispatchTests(unittest.TestCase):
    """Exercise stratum CLI dispatch across subcommands from unrelated and source CWDs."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='stratum-cli-cwd-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.unrelated = self.base / 'unrelated_cwd'
        self.unrelated.mkdir()
        self.knowledge = self.base / 'knowledge'
        self.source = self.base / 'source'

        (self.knowledge / 'docs').mkdir(parents=True)
        (self.knowledge / 'docs/guide.md').write_text(
            '# CWD Guide\nUnique token alpha_cwd_token in guide.\n',
            encoding='utf-8',
        )
        (self.knowledge / 'context/knowledge').mkdir(parents=True)
        (self.knowledge / 'context/workspace.json').write_text(
            '{"index_paths": ["docs", "source/src"]}\n',
            encoding='utf-8',
        )
        (self.knowledge / 'src/stratumkb').mkdir(parents=True)
        (self.knowledge / 'src/stratumkb/sample.py').write_text(
            '"""Sample module."""\n\n\ndef sample_fn():\n    """Return sample."""\n    return 1\n',
            encoding='utf-8',
        )

        (self.source / 'src').mkdir(parents=True)
        app_path = self.source / 'src/app.py'
        app_bytes = b'def cwd_helper():\n    return "beta_cwd_source"\n'
        app_path.write_bytes(app_bytes)

        taxonomy = {
            'schema_version': 1,
            'domains': [{'id': 'reliability', 'label': 'Reliability'}],
            'mechanisms': [{'id': 'retry', 'label': 'Retry'}],
        }
        (self.knowledge / 'context/knowledge/taxonomy.json').write_text(
            json.dumps(taxonomy), encoding='utf-8',
        )
        evidence = {
            'id': 'evidence:cwd-check',
            'schema_version': 1,
            'kind': 'observation',
            'mode': 'static',
            'title': 'CWD test evidence',
            'summary': 'Verify CWD independence.',
            'scope': 'Synthetic fixture.',
            'sources': [{'path': 'source/src/app.py', 'anchor': 'def cwd_helper', 'sha256': sha256_bytes(app_bytes)}],
        }
        (self.knowledge / 'context/knowledge/evidence-cwd.json').write_text(
            json.dumps(evidence), encoding='utf-8',
        )
        capability = {
            'schema_version': 1,
            'id': 'capability:cwd-check',
            'title': 'CWD check capability',
            'summary': 'Locate CWD test evidence.',
            'scope': 'Synthetic fixture.',
            'domains': ['reliability'],
            'mechanisms': ['retry'],
            'aliases': ['cwd check'],
            'validation': 'static_observed',
            'evidence': [{'id': 'evidence:cwd-check', 'role': 'support'}],
        }
        (self.knowledge / 'context/knowledge/capability-cwd.json').write_text(
            json.dumps(capability), encoding='utf-8',
        )
        question = {
            'schema_version': 1,
            'id': 'question:cwd-runtime',
            'title': 'CWD runtime question',
            'summary': 'Investigate CWD runtime behavior.',
            'scope': 'Synthetic fixture.',
            'aliases': ['cwd runtime'],
            'next_check': 'Run from unrelated CWD.',
            'routes': [{'path': 'source/src/app.py', 'anchor': 'def cwd_helper'}],
        }
        (self.knowledge / 'context/knowledge/question-cwd.json').write_text(
            json.dumps(question), encoding='utf-8',
        )

    def run_cli(self, *args, cwd=None, env=None, expected_code=0):
        merged_env = {**checkout_environment(self.source), **(env or {}), 'PYTHONPATH': SRC_PATH}
        result = subprocess.run(
            [sys.executable, '-m', 'stratumkb', *map(str, args)],
            cwd=cwd or self.unrelated,
            env=merged_env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if expected_code is not None:
            self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
        return result

    def test_all_subcommands_via_env_var_from_unrelated_and_source_cwds(self):
        env = {**checkout_environment(self.source), KNOWLEDGE_ROOT_VARIABLE: str(self.knowledge)}
        for cwd in (self.unrelated, self.source):
            with self.subTest(cwd=cwd.name):
                self.assertIn('Indexed', self.run_cli('build', cwd=cwd, env=env).stdout)
                self.assertIn('Fresh:', self.run_cli('check', cwd=cwd, env=env).stdout)
                self.assertIn('"lexical_search": true', self.run_cli('features', '--json', cwd=cwd, env=env).stdout)
                self.assertIn('docs/guide.md', self.run_cli('search', 'alpha_cwd_token', cwd=cwd, env=env).stdout)
                self.assertIn('source/src/app.py', self.run_cli('search', 'beta_cwd_source', '--kind', 'source', cwd=cwd, env=env).stdout)
                self.assertIn('def cwd_helper', self.run_cli('read', 'source/src/app.py', cwd=cwd, env=env).stdout)
                self.assertIn('capability:cwd-check', self.run_cli('goal', 'cwd check', cwd=cwd, env=env).stdout)
                self.assertIn('source/src/app.py', self.run_cli('context', 'cwd check', cwd=cwd, env=env).stdout)
                self.assertIn('question:cwd-runtime', self.run_cli('history', 'cwd runtime', cwd=cwd, env=env).stdout)
                self.assertIn('source/src/app.py', self.run_cli('show', 'evidence:cwd-check', cwd=cwd, env=env).stdout)
                self.assertIn('Local check passed', self.run_cli('author', 'check', 'context/knowledge/evidence-cwd.json', cwd=cwd, env=env).stdout)
                ref = json.loads(self.run_cli('author', 'ref', 'source/src/app.py', 'def cwd_helper', cwd=cwd, env=env).stdout)
                self.assertEqual(ref['path'], 'source/src/app.py')
                self.assertIn('Generated:', self.run_cli('tooldocs', cwd=cwd, env=env).stdout)
                self.assertIn('Fresh:', self.run_cli('tooldocs', '--check', cwd=cwd, env=env).stdout)

    def test_knowledge_root_before_and_after_subcommands_including_equals_syntax(self):
        # Also verify CLI --knowledge-root overrides an invalid STRATUMKB_KNOWLEDGE_ROOT.
        env = {**checkout_environment(self.source), KNOWLEDGE_ROOT_VARIABLE: str(self.base / 'wrong-root')}
        self.run_cli('--knowledge-root', self.knowledge, 'build', cwd=self.unrelated, env=env)
        self.run_cli('tooldocs', '--knowledge-root', self.knowledge, cwd=self.unrelated, env=env)

        invocations = [
            ('--knowledge-root', self.knowledge, 'check'),
            ('check', '--knowledge-root', self.knowledge),
            (f'--knowledge-root={self.knowledge}', 'check'),
            ('check', f'--knowledge-root={self.knowledge}'),
            ('features', '--json', '--knowledge-root', self.knowledge),
            ('search', 'beta_cwd_source', '--kind', 'source', '--knowledge-root', self.knowledge),
            ('search', f'--knowledge-root={self.knowledge}', 'alpha_cwd_token', '--limit', '2'),
            ('read', 'source/src/app.py', '--knowledge-root', self.knowledge),
            ('goal', 'cwd check', f'--knowledge-root={self.knowledge}'),
            ('context', 'cwd check', '--knowledge-root', self.knowledge),
            ('history', 'cwd runtime', f'--knowledge-root={self.knowledge}'),
            ('show', 'evidence:cwd-check', '--knowledge-root', self.knowledge),
            ('author', 'check', 'context/knowledge/evidence-cwd.json', '--knowledge-root', self.knowledge),
            ('tooldocs', '--check', f'--knowledge-root={self.knowledge}'),
        ]
        for cwd in (self.unrelated, self.source):
            for args in invocations:
                with self.subTest(cwd=cwd.name, args=args):
                    self.run_cli(*args, cwd=cwd, env=env)

        # Last --knowledge-root wins when specified both before and after.
        self.run_cli('--knowledge-root', self.base / 'missing', 'check', '--knowledge-root', self.knowledge,
                     cwd=self.unrelated, env=env)

    def test_domain_commands_from_unrelated_and_mod_cwds(self):
        legacy_kb = self.base / 'legacy-kb'
        mods = self.base / 'legacy-mods'
        (legacy_kb / 'reference/cvars').mkdir(parents=True)
        (legacy_kb / 'reference/cvars/cvar-cache.tsv').write_text(
            'r.Nanite.CwdTest\tfixture\t1\tCWD domain test cvar\n',
            encoding='utf-8',
        )
        (legacy_kb / 'context/knowledge').mkdir(parents=True)
        (legacy_kb / 'context/knowledge/taxonomy.json').write_text(
            json.dumps({
                'schema_version': 1,
                'domains': [{'id': 'rendering', 'label': 'Rendering'}],
                'mechanisms': [{'id': 'cvar', 'label': 'CVar'}],
            }),
            encoding='utf-8',
        )
        (mods / 'projects/ModA').mkdir(parents=True)
        (mods / 'projects/ModA/init.lua').write_text('function cwd_lua() end\n', encoding='utf-8')
        env = checkout_environment(mods, legacy=True)
        for cwd in (self.unrelated, mods):
            with self.subTest(cwd=cwd.name):
                self.run_cli('build', '--knowledge-root', legacy_kb, cwd=cwd, env=env)
                self.run_cli('check', f'--knowledge-root={legacy_kb}', cwd=cwd, env=env)
                self.assertIn('r.Nanite.CwdTest = 1', self.run_cli('cvar', 'r.Nanite.CwdTest', '--knowledge-root', legacy_kb, cwd=cwd, env=env).stdout)
                self.assertIn('r.Nanite.CwdTest', self.run_cli('subsystem', 'nanite', f'--knowledge-root={legacy_kb}', cwd=cwd, env=env).stdout)

    def test_double_dash_stops_flag_extraction_and_forwards_literally(self):
        self.run_cli('--knowledge-root', self.knowledge, 'build', cwd=self.unrelated)
        env = {**checkout_environment(self.source), KNOWLEDGE_ROOT_VARIABLE: str(self.knowledge)}
        # --knowledge-root after -- is NOT extracted as a root flag; search receives it as query.
        result = self.run_cli('search', '--', '--knowledge-root', cwd=self.unrelated, env=env)
        self.assertIn('No matches', result.stdout)
        # Combined: leading --knowledge-root is extracted, trailing -- stops extraction.
        result = self.run_cli('search', '--knowledge-root', self.knowledge, '--', '--knowledge-root',
                              cwd=self.unrelated)
        self.assertIn('No matches', result.stdout)
        # Subcommands that do not take positional arguments reject forwarded --knowledge-root.
        rejected = self.run_cli('check', '--', '--knowledge-root', cwd=self.unrelated, env=env, expected_code=2)
        self.assertIn('unrecognized arguments: -- --knowledge-root', rejected.stderr)

    def test_help_and_version_forwarding_without_valid_root(self):
        self.assertIn('Persistent knowledge', self.run_cli('--help', cwd=self.unrelated).stdout)
        self.assertIn('Persistent knowledge', self.run_cli('-h', cwd=self.unrelated).stdout)
        self.assertIn('StratumKB', self.run_cli('--version', cwd=self.unrelated).stdout)
        missing = self.base / 'missing'
        for args in (
            ('check', '--help'),
            ('search', '-h', '--knowledge-root', missing),
            ('--knowledge-root', missing, 'author', '--help'),
            ('tooldocs', '--help'),
            ('demo', '--help'),
            ('snapshot', 'freeze', '--help'),
        ):
            with self.subTest(args=args):
                result = self.run_cli(*args, cwd=self.unrelated)
                self.assertIn('usage:', result.stdout)

    def test_missing_and_empty_knowledge_root_errors(self):
        for cwd in (self.unrelated, self.knowledge):
            for args, fragment in (
                (('--knowledge-root',), 'expected one argument'),
                (('check', '--knowledge-root'), 'expected one argument'),
                (('--knowledge-root', '--help'), 'expected one argument'),
                (('check', '--knowledge-root', '--help'), 'expected one argument'),
                (('--knowledge-root', ''), 'must not be empty'),
                (('--knowledge-root=',), 'must not be empty'),
                (('--knowledge-root=', 'check'), 'must not be empty'),
                (('check', '--knowledge-root='), 'must not be empty'),
                (('check', '--knowledge-root', ''), 'must not be empty'),
            ):
                with self.subTest(cwd=cwd.name, args=args):
                    result = self.run_cli(*args, cwd=cwd, expected_code=2)
                    self.assertIn(fragment, result.stderr)

    def test_demo_and_snapshot_knowledge_do_not_interfere(self):
        demo_dir = self.base / 'demo-out'
        result = self.run_cli('demo', demo_dir, cwd=self.unrelated)
        self.assertIn('Fresh:', result.stdout)
        self.assertTrue((demo_dir / 'knowledge/context/reference.sqlite3').is_file())

        # snapshot freeze --knowledge must reach snapshot intact (not intercepted by --knowledge-root).
        git_kb = self.base / 'git-kb'
        (git_kb / 'docs').mkdir(parents=True)
        (git_kb / 'docs/readme.md').write_text('# Git KB\nSnapshot test.\n', encoding='utf-8')
        (git_kb / '.gitignore').write_text('/context/\n', encoding='utf-8')
        subprocess.run(['git', 'init', '-q', '--template='], cwd=git_kb, check=True)
        subprocess.run(['git', 'add', '.'], cwd=git_kb, check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'init'], cwd=git_kb, check=True)
        wheel = build_minimal_wheel(self.base / 'stratumkb-0.1.0-py3-none-any.whl')
        frozen = self.base / 'frozen-snapshot'
        freeze_result = self.run_cli('snapshot', 'freeze', frozen, '--knowledge', git_kb,
                                     '--tool-wheel', wheel, cwd=self.unrelated)
        self.assertIn(str(frozen), freeze_result.stdout)
        verify_result = self.run_cli('snapshot', 'verify', frozen, cwd=self.unrelated)
        self.assertIn('Verified snapshot', verify_result.stdout)


if __name__ == '__main__':
    unittest.main()
