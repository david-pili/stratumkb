"""Run the public tools against synthetic data from a clean checkout."""

import json
import re
import shutil
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from context_paths import PROFILE_VARIABLE, SOURCE_ROOT_VARIABLE, checkout_environment
from context_snapshot import KNOWLEDGE, SOURCE


ROOT = Path(__file__).resolve().parents[1]


class DemoTests(unittest.TestCase):
    def cli(self, root, script, *arguments, env=None, success=True):
        result = subprocess.run([sys.executable, f'tools/{script}.py', *map(str, arguments)],
                                cwd=root, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout if success else result.stderr

    def test_bare_clone_reports_missing_inputs(self):
        env = checkout_environment(ROOT)
        self.assertNotIn('subsystem', self.cli(ROOT, 'context_index', '--help', env=env))
        env[PROFILE_VARIABLE] = 'stalker2'
        missing = self.cli(ROOT, 'context_index', 'metadata-build', env=env, success=False)
        self.assertIn('Missing metadata inputs:', missing)
        missing = self.cli(ROOT, 'context_author', 'check', 'context/knowledge/sample.json', success=False)
        self.assertIn('context_demo.py', missing)

    def test_stalker2_profile_preserves_cvars_docs_and_mod_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            knowledge = base / 'knowledge'
            mods = base / 'mods'
            shutil.copytree(ROOT / 'tools', knowledge / 'tools')
            shutil.copytree(ROOT / 'fixtures/demo/knowledge/context/knowledge',
                            knowledge / 'context/knowledge')
            for relative, body in {
                'reference/cvars/cvar-cache.tsv': 'r.Nanite.Test\tfixture\t1\tNanite quality control\n',
                'reference/ue4ss/docs/Test.md': '# Test API\nSynthetic engine contract.\n',
            }.items():
                path = knowledge / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body)
            source = mods / 'projects/FSRControlPanel/main.lua'
            source.parent.mkdir(parents=True)
            source.write_text('function demo_engine() end\n')
            env = checkout_environment(mods, legacy=True)
            self.cli(knowledge, 'context_index', 'build', env=env)
            self.assertIn('Fresh:', self.cli(knowledge, 'context_index', 'check', env=env))
            self.assertIn('r.Nanite.Test = 1', self.cli(knowledge, 'context_index', 'cvar', 'r.Nanite.Test', env=env))
            self.assertIn('Test.md', self.cli(knowledge, 'context_index', 'search', 'contract', '--kind', 'doc', env=env))
            self.assertIn('projects/FSRControlPanel/main.lua', self.cli(knowledge, 'context_index', 'search', 'demo_engine', '--kind', 'source', env=env))
            self.assertIn('r.Nanite.Test', self.cli(knowledge, 'context_index', 'subsystem', 'nanite', env=env))
            env[PROFILE_VARIABLE] = 'engineering'
            self.assertIn('profile changed', self.cli(knowledge, 'context_index', 'check', env=env, success=False))
            self.cli(knowledge, 'context_index', 'build', env=env)
            self.assertFalse((knowledge / 'context/cvar-prefixes.tsv').exists())
            with sqlite3.connect(knowledge / 'context/reference.sqlite3') as db:
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='cvars'").fetchone())

    def test_demo_queue_retries_and_stops_at_attempt_limit(self):
        script = """
from queue import JobQueue
from retry import retry_delay
assert [retry_delay(n) for n in (0, 1, 4, 5, 100)] == [1, 2, 16, 30, 30]
queue = JobQueue()
attempts, delays = [], []
def job():
    attempts.append(1)
    if len(attempts) < 3:
        raise RuntimeError('transient')
queue.submit(job)
while queue.run_one(delays.append):
    pass
assert len(attempts) == 3 and delays == [1, 2]
queue = JobQueue(max_attempts=1)
queue.submit(lambda: 1 / 0)
try:
    queue.run_one(delays.append)
except ZeroDivisionError:
    pass
else:
    raise AssertionError('final failure must propagate')
assert not queue.run_one(delays.append)
"""
        subprocess.run([sys.executable, '-c', script],
                       cwd=ROOT / 'fixtures/demo/source/src', check=True, timeout=10)

    def test_readme_quick_start_verbatim(self):
        commands = re.search(r'```sh\n(.*?)\n```', (ROOT / 'README.md').read_text(), re.S)[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / 'tools', root / 'tools')
            shutil.copytree(ROOT / 'fixtures', root / 'fixtures')
            result = subprocess.run(['bash', '-eu', '-c', commands], cwd=root,
                                    env=checkout_environment(root / 'unused'),
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for expected in ('Fresh:', 'source/src/retry.py', 'docs/retry-policy.md', 'sha256'):
                self.assertIn(expected, result.stdout)

    def test_docs_only_without_catalog_or_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / 'tools', root / 'tools')
            (root / 'docs').mkdir()
            (root / 'docs/guide.md').write_text('# Guide\nQueue backoff policy.\n')
            env = checkout_environment(root / 'unused')
            env.pop(SOURCE_ROOT_VARIABLE)
            env[PROFILE_VARIABLE] = 'engineering'
            self.cli(root, 'context_index', 'build', env=env)
            self.assertIn('Fresh:', self.cli(root, 'context_index', 'check', env=env))
            self.assertIn('docs/guide.md', self.cli(root, 'context_index', 'search', 'backoff', '--kind', 'doc', env=env))
            self.assertFalse((root / 'context/cvar-prefixes.tsv').exists())
            for command in ('goal', 'context', 'history', 'show'):
                self.assertIn('No curated knowledge records', self.cli(root, 'context_index', command,
                                                                      'backoff', env=env))
            (root / '.gitignore').write_text('/context/\n__pycache__/\n')
            subprocess.run(['git', 'init', '-q', '--template='], cwd=root, check=True)
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                            '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Docs only'], cwd=root, check=True)
            # Controller directories must live outside the input checkout.
            with tempfile.TemporaryDirectory() as controller:
                frozen = Path(controller) / 'snapshot'
                trial = Path(controller) / 'trial'
                self.cli(ROOT, 'context_snapshot', 'freeze', frozen, '--knowledge', root)
                self.cli(ROOT, 'context_snapshot', 'prepare', frozen, trial)
                self.assertIn('Verified trial', self.cli(ROOT, 'context_snapshot', 'verify', trial))
                self.assertEqual({p.name for p in (trial / 'workspace').iterdir()}, {'knowledge'})
                self.assertIn('docs/guide.md', self.cli(trial / 'workspace/knowledge', 'context_index',
                                                       'search', 'backoff', '--kind', 'doc', env=env))

    def test_demo_retrieval_authoring_and_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            demo = temp / 'example workspace'
            self.assertIn('Fresh:', self.cli(ROOT, 'context_demo', demo))
            knowledge = demo / KNOWLEDGE
            env = checkout_environment(demo / SOURCE)
            source = 'source/src/retry.py'
            excerpt = self.cli(knowledge, 'context_index', 'search', 'retry_delay', '--kind', 'source', env=env)
            self.assertIn(source, excerpt)
            docs = self.cli(knowledge, 'context_index', 'search', 'backoff', '--kind', 'doc', env=env)
            self.assertIn('docs/retry-policy.md', docs)
            self.assertIn('No curated match', self.cli(knowledge, 'context_index', 'goal', 'Nanite tuning', env=env))
            self.assertNotIn('subsystem', self.cli(knowledge, 'context_index', 'goal', 'Nanite tuning', env=env))
            ref = json.loads(self.cli(knowledge, 'context_author', 'ref', source,
                                      'def retry_delay', env=env))
            record = {'id': 'evidence:demo-retry', 'schema_version': 1, 'kind': 'observation',
                      'mode': 'static', 'title': 'Synthetic job retry', 'summary': 'A fixture helper.',
                      'scope': 'Synthetic fixture.', 'sources': [ref]}
            record_path = 'context/knowledge/demo-retry.json'
            (knowledge / record_path).write_text(json.dumps(record), encoding='utf-8')
            self.assertIn('Local check passed', self.cli(knowledge, 'context_author', 'check', record_path, env=env))
            self.cli(knowledge, 'context_index', 'build', env=env)
            self.assertIn(source, self.cli(knowledge, 'context_index', 'show', 'evidence:demo-retry', env=env))
            moved = demo / 'relocated-source'
            (demo / SOURCE).rename(moved)
            env = checkout_environment(moved)
            self.assertIn('Fresh:', self.cli(knowledge, 'context_index', 'check', env=env))
            self.assertIn(source, self.cli(knowledge, 'context_index', 'show', 'evidence:demo-retry', env=env))
            moved.rename(demo / SOURCE)
            env = checkout_environment(demo / SOURCE)

            frozen = temp / 'frozen'
            trial = temp / 'trial'
            self.cli(ROOT, 'context_snapshot', 'freeze', frozen, '--knowledge', knowledge, '--source', demo / SOURCE)
            self.assertIn('Verified snapshot', self.cli(ROOT, 'context_snapshot', 'verify', frozen))
            self.cli(ROOT, 'context_snapshot', 'prepare', frozen, trial)
            self.assertIn('Verified trial', self.cli(ROOT, 'context_snapshot', 'verify', trial))
            self.assertFalse((trial / 'workspace' / KNOWLEDGE / record_path).exists())

    def test_configurable_source_roots_and_stale_source(self):
        with tempfile.TemporaryDirectory() as directory:
            demo = Path(directory) / 'demo'
            self.cli(ROOT, 'context_demo', demo)
            knowledge = demo / KNOWLEDGE
            project = demo / SOURCE
            env = checkout_environment(project)
            code = project / 'service' / 'job.ts'
            code.parent.mkdir()
            code.write_text('export const job_retry_limit = 3;\n', encoding='utf-8')
            config = knowledge / 'context/workspace.json'
            config.write_text('{"index_paths":["source/service"]}\n', encoding='utf-8')
            self.cli(knowledge, 'context_index', 'check', env=env, success=False)
            self.cli(knowledge, 'context_index', 'build', env=env)
            result = self.cli(knowledge, 'context_index', 'search', 'job_retry_limit', '--kind', 'source', env=env)
            self.assertIn('source/service/job.ts:1', result)
            code.write_text('export const job_retry_limit = 4;\n', encoding='utf-8')
            result = self.cli(knowledge, 'context_index', 'search', 'job_retry_limit', env=env)
            self.assertIn('Source changed', result)
            self.assertNotIn('= 3', result)

            config.write_text('{"index_paths":["docs"]}\n', encoding='utf-8')
            env.pop(SOURCE_ROOT_VARIABLE)
            self.cli(knowledge, 'context_index', 'build', env=env)
            self.assertIn('Fresh:', self.cli(knowledge, 'context_index', 'check', env=env))
            for invalid in ('{"index_paths":"docs"}', '{"index_paths":["../outside"]}',
                            '{"index_paths":["missing"]}', '{"index_paths":["context/reference.sqlite3"]}'):
                config.write_text(invalid)
                self.cli(knowledge, 'context_index', 'build', env=env, success=False)
