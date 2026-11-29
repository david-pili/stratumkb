"""Run the public tools against synthetic data from a clean checkout."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from context_snapshot import KNOWLEDGE, MODS


ROOT = Path(__file__).resolve().parents[1]


class DemoTests(unittest.TestCase):
    def cli(self, root, script, *arguments, env=None, success=True):
        result = subprocess.run([sys.executable, f'tools/{script}.py', *map(str, arguments)],
                                cwd=root, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout if success else result.stderr

    def test_bare_clone_reports_missing_inputs(self):
        missing = self.cli(ROOT, 'context_index', 'build', success=False)
        self.assertIn('Missing text index inputs:', missing)
        self.assertIn('context_demo.py', missing)
        missing = self.cli(ROOT, 'context_index', 'metadata-build', success=False)
        self.assertIn('Missing metadata inputs:', missing)
        missing = self.cli(ROOT, 'context_author', 'check', 'context/knowledge/sample.json', success=False)
        self.assertIn('context_demo.py', missing)

    def test_demo_retrieval_authoring_and_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            demo = temp / 'example workspace'
            self.assertIn('Fresh:', self.cli(ROOT, 'context_demo', demo))
            knowledge = demo / KNOWLEDGE
            env = dict(os.environ, STALKER2_MODS_ROOT=str(demo / MODS))
            cvar = self.cli(knowledge, 'context_index', 'cvar', 'r.Demo.Visibility', env=env)
            self.assertIn('r.Demo.Visibility = 1', cvar)
            source = 'projects/FSRControlPanel/demo.lua'
            excerpt = self.cli(knowledge, 'context_index', 'search', 'demo_visibility', '--kind', 'source', env=env)
            self.assertIn(source, excerpt)
            ref = json.loads(self.cli(knowledge, 'context_author', 'ref', source,
                                      'local function demo_visibility', env=env))
            record = {'id': 'evidence:demo-visibility', 'schema_version': 1, 'kind': 'observation',
                      'mode': 'static', 'title': 'Synthetic visibility', 'summary': 'A fixture helper.',
                      'scope': 'Synthetic fixture.', 'sources': [ref]}
            record_path = 'context/knowledge/demo-visibility.json'
            (knowledge / record_path).write_text(json.dumps(record), encoding='utf-8')
            self.assertIn('Local check passed', self.cli(knowledge, 'context_author', 'check', record_path, env=env))

            frozen = temp / 'frozen'
            trial = temp / 'trial'
            self.cli(ROOT, 'context_snapshot', 'freeze', frozen, '--knowledge', knowledge, '--mods', demo / MODS)
            self.assertIn('Verified snapshot', self.cli(ROOT, 'context_snapshot', 'verify', frozen))
            self.cli(ROOT, 'context_snapshot', 'prepare', frozen, trial)
            self.assertIn('Verified trial', self.cli(ROOT, 'context_snapshot', 'verify', trial))
            self.assertFalse((trial / 'workspace' / KNOWLEDGE / record_path).exists())
