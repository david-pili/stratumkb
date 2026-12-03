"""Feature policy resolution, cooperative gates and invariant evidence tests."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import context_demo
import context_features as features
import context_knowledge as knowledge
from context_paths import checkout_environment


class FeaturePolicies(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.environment = patch.dict(os.environ, checkout_environment(None), clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def policy(self, switches):
        path = self.root / features.POLICY
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({'schema_version': 1, 'switches': switches}))

    def test_presets_precedence_and_profile(self):
        self.assertTrue(all(features.load(self.root)['switches'].values()))
        self.assertFalse(any(features.resolve('off')['switches'].values()))
        self.policy({'knowledge': False, 'exact_lookup': True})
        state = features.inspect(self.root)
        self.assertTrue(state['declared']['exact_lookup'])
        self.assertFalse(state['effective']['exact_lookup'])
        self.assertFalse(state['available']['domain'])
        with patch.dict(os.environ, STRATUMKB_PROFILE='unreal-engine'):
            state = features.inspect(self.root)
            self.assertEqual(state['profile'], 'unreal-engine')
            self.assertTrue(state['effective']['domain'])

    def test_malformed(self):
        for value in ([], {}, {'schema_version': True, 'switches': {}},
                      {'schema_version': 2, 'switches': {}},
                      {'schema_version': 1, 'switches': {'unknown': True}},
                      {'schema_version': 1, 'switches': {'knowledge': 1}},
                      {'schema_version': 1, 'switches': {}, 'extra': False}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                features.resolve(value)

    def test_no_index_inspection_and_direct_gates(self):
        tools = self.root / 'tools'
        tools.mkdir()
        for name in context_demo.RUNTIME_TOOLS:
            (tools / name).write_bytes((context_demo.ROOT / 'tools' / name).read_bytes())
        self.policy(features.resolve('off')['switches'])
        for command in (['features', '--json'], ['search', 'x'], ['read', 'absent.txt'],
                        ['show', 'capability:x'], ['goal', 'x'], ['context', 'x'], ['history', 'x']):
            result = subprocess.run([sys.executable, str(tools / 'context_index.py'), *command],
                                    capture_output=True, text=True)
            if command[0] == 'features':
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(any(json.loads(result.stdout)['effective'].values()))
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Feature disabled:', result.stderr)
                self.assertNotIn('Missing text index', result.stderr)
        for command in (['template', 'question', 'question:x'], ['types'],
                        ['ref', 'absent.txt', 'x'], ['check', 'absent.json']):
            result = subprocess.run([sys.executable, str(tools / 'context_author.py'), *command],
                                    capture_output=True, text=True)
            self.assertIn('Feature disabled:', result.stderr)
            self.assertNotIn('Missing', result.stderr)

    def test_domain_cli_gates_precede_missing_indexes_and_originals(self):
        tools = self.root / 'tools'
        tools.mkdir()
        for path in (context_demo.ROOT / 'tools').glob('context_*.py'):
            (tools / path.name).write_bytes(path.read_bytes())
        self.policy(features.resolve('off')['switches'])
        env = dict(os.environ, STRATUMKB_PROFILE='unreal-engine')
        for command in (['cvar', 'r.Test'], ['subsystem', 'nanite'],
                        ['metadata-search', 'weather'], ['metadata-detail', 'class:absent'],
                        ['metadata-resolve', 'class:absent'], ['metadata-code', 'class:absent']):
            result = subprocess.run([sys.executable, str(tools / 'context_index.py'), *command],
                                    env=env, capture_output=True, text=True)
            self.assertIn('Feature disabled:', result.stderr)
            self.assertNotIn('Missing', result.stderr)

    def catalog(self):
        (self.root / 'docs').mkdir()
        source = self.root / 'docs/evidence.md'
        source.write_text('# Reliable queue\nEvidence anchor\n')
        directory = self.root / 'context/knowledge'
        directory.mkdir(parents=True)
        taxonomy = {'schema_version': 1, 'domains': [{'id': 'queue', 'label': 'Queue'}],
                    'mechanisms': [{'id': 'retry', 'label': 'Retry'}]}
        evidence = {'schema_version': 1, 'id': 'evidence:queue', 'title': 'Queue research history',
                    'summary': 'Observed retries.', 'scope': 'Fixture only.', 'kind': 'observation',
                    'mode': 'static', 'sources': [{'path': 'docs/evidence.md', 'anchor': 'Evidence anchor',
                                                 'sha256': knowledge.digest(source.read_bytes())}]}
        capability = {'schema_version': 1, 'id': 'capability:queue', 'title': 'Reliable queue',
                      'summary': 'Queue controls.', 'scope': 'Fixture only.', 'domains': ['queue'],
                      'mechanisms': ['retry'], 'aliases': ['retry policy'], 'validation': 'static_observed',
                      'evidence': [{'id': 'evidence:queue', 'role': 'support'}]}
        for name, item in [('taxonomy', taxonomy), ('evidence', evidence), ('capability', capability)]:
            (directory / (name + '.json')).write_text(json.dumps(item))
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        knowledge.build_catalog(self.root, db, {})
        return db

    def test_exact_only_history_and_safeguards(self):
        db = self.catalog()
        self.policy({'objective_matching': False})
        self.assertIn('capability:queue', knowledge.query(self.root, db, 'goal', 'capability:queue', 3))
        self.assertIn('No curated match', knowledge.query(self.root, db, 'goal', 'retry policy', 3))
        self.policy({'research_history': False})
        report = knowledge.query(self.root, db, 'context', 'retry policy', 3, budget=1000)
        self.assertIn('capability:queue', report)
        self.assertNotIn('evidence:queue', report)
        self.assertLessEqual(len((report + '\n').encode()), 1000)
        (self.root / 'docs/evidence.md').write_text('changed evidence')
        self.assertIn('requires review', knowledge.query(self.root, db, 'show', 'capability:queue', 3))
        self.assertNotIn('Queue research history', knowledge.query(self.root, db, 'show', 'capability:queue', 3))

    def test_packets_without_knowledge_do_not_access_catalog(self):
        self.policy({'knowledge': False, 'domain': False})
        report = knowledge.query(self.root, None, 'context', 'unknown objective', 3, budget=256)
        self.assertIn('No curated knowledge', report)
        self.assertLessEqual(len((report + '\n').encode()), 256)
        self.policy(features.resolve('off')['switches'])
        with self.assertRaisesRegex(ValueError, 'Feature disabled'):
            knowledge.query(self.root, None, 'context', 'x', 3)

    def test_disabled_domain_apis_do_not_touch_resources(self):
        import context_metadata as metadata
        import context_subsystem as subsystem
        import context_code_refs as code
        import context_research_routes as routes
        import context_unreal_engine as domain
        self.policy({'domain': False})
        for operation in (lambda: metadata.search(self.root, 'x'),
                          lambda: metadata.detail(self.root, 'x'),
                          lambda: metadata.code_links(self.root, 'x'),
                          lambda: subsystem.discover(self.root, None, 'lumen'),
                          lambda: code.references(self.root, '/Script/Test'),
                          lambda: domain.candidate_references(self.root, None, None, None)):
            with self.assertRaisesRegex(ValueError, 'Feature disabled'):
                operation()
        self.assertIsNone(routes.metadata_leads(self.root, 'weather'))

    def test_cvar_and_history_lexical_results_are_filtered_before_limit(self):
        tools = self.root / 'tools'
        tools.mkdir()
        for name in context_demo.RUNTIME_TOOLS:
            (tools / name).write_bytes((context_demo.ROOT / 'tools' / name).read_bytes())
        self.policy({'domain': False, 'research_history': False})
        with closing(sqlite3.connect(self.root / 'context/reference.sqlite3')) as db:
            db.execute('CREATE VIRTUAL TABLE search USING fts5(kind UNINDEXED,title,path UNINDEXED,line UNINDEXED,body)')
            db.execute('CREATE TABLE knowledge(id, path, sha256, body)')
            db.execute("INSERT INTO knowledge VALUES('evidence:secret','context/knowledge/secret.json','','{}')")
            for kind, path, body in [('cvar','cache.tsv','secret CVar'),
                                     ('notes','context/knowledge/secret.json','secret history'),
                                     ('doc','docs/safe.md','secret documentation')]:
                db.execute('INSERT INTO search VALUES(?,?,?,?,?)', (kind, 'Fixture', path, 1, body))
            db.commit()
        result = subprocess.run([sys.executable, str(tools / 'context_index.py'), 'search', 'secret', '--limit', '1'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('documentation', result.stdout)
        self.assertNotIn('CVar', result.stdout)
        self.assertNotIn('history', result.stdout)

    def test_demo_policy_arms_build_identical_indexes_without_domain_modules(self):
        import context_snapshot as snapshot
        demo = self.root / 'demo'
        context_demo.create(demo)
        script = context_demo.ROOT / 'tools/context_snapshot.py'
        frozen = self.root / 'snapshot'
        command = [sys.executable, str(script)]
        subprocess.run([*command, 'freeze', str(frozen), '--knowledge', str(demo / 'knowledge'),
                        '--source', str(demo / 'source')], check=True, capture_output=True)
        arms = []
        for name in ('full', 'off'):
            arm = self.root / name
            subprocess.run([*command, 'prepare', str(frozen), str(arm), '--features', name],
                           check=True, capture_output=True)
            arms.append(snapshot.verify(arm))
            self.assertFalse((arm / 'workspace/knowledge/tools/context_unreal_engine.py').exists())
        self.assertEqual(snapshot.differences(arms[0]['files'], arms[1]['files']),
                         {'knowledge/context/features.json'})

    def test_metadata_routes_keep_enabled_contributors(self):
        import context_research_routes as routes
        self.policy({'code_links': False})
        (self.root / 'context/metadata-current.json').write_text('{}')
        with patch.object(routes.context_metadata, 'search', return_value='class:/Script/Test.HUD'):
            report = routes.metadata_leads(self.root, 'hud')
        self.assertIn('class:/Script/Test.HUD', report)
        self.assertIn('metadata-detail', report)
        self.assertNotIn('metadata-code', report)


if __name__ == '__main__':
    unittest.main()
