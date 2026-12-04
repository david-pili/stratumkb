"""Direct pinned evidence expansion, integrity, policy and byte-budget contracts."""

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from stratumkb import context_knowledge as knowledge
from stratumkb.context_paths import checkout_environment
import test_context_demo as demo_checks


class EvidenceExpansion(unittest.TestCase):
    cli = demo_checks.DemoTests.cli

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = checkout_environment(None)
        self.put('context/workspace.json', json.dumps({'index_paths': ['originals']}))
        self.put('context/knowledge/taxonomy.json', json.dumps({
            'schema_version': 1, 'domains': [{'id': 'test', 'label': 'Test'}],
            'mechanisms': [{'id': 'test', 'label': 'Test'}]}))
        self.put('originals/one.txt', 'first anchor\ncontext\n')
        self.put('originals/main.lua', 'local function first()\n return 1\nend\n'
                 'local function second()\n return 2\nend\n')
        self.put('originals/engine.lua', '\n' * 103 + 'function M.write(value)\n'
                 ' if value then dispatch(function() return "end" end) end\n return value\nend\n')
        self.put('originals/guide.md', '# Guide\nA prose anchor.\n')
        pairs = [('originals/one.txt', 'first anchor'), ('originals/main.lua', 'local function first'),
                 ('originals/main.lua', 'local function second'), ('originals/engine.lua', 'function M.write'),
                 ('originals/guide.md', 'A prose anchor.')]
        self.item = {'schema_version': 1, 'id': 'evidence:fixture', 'kind': 'observation',
                     'mode': 'reported', 'title': 'Fixture', 'summary': 'Synthetic summary.',
                     'scope': 'Synthetic text only.', 'sources': [
                         {'path': path, 'anchor': anchor, 'sha256': knowledge.digest((self.root / path).read_bytes())}
                         for path, anchor in pairs]}
        self.save()
        self.build()

    def put(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')

    def save(self):
        self.put('context/knowledge/evidence.json', json.dumps(self.item))

    def build(self):
        self.cli(self.root, 'context_index', 'build', env=self.env)

    def show(self, *args, success=True):
        return self.cli(self.root, 'context_index', 'show', self.item['id'], *args,
                        env=self.env, success=success)

    def inventory(self):
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob('*') if p.is_file()}

    def test_cli_selection_budget_and_no_mutation(self):
        before = self.inventory()
        ordinary = self.show()
        for budget in [256, 500, 1000, 1800, 2500, 6000, 16384]:
            for args in [('--sources',), ('--source', '4')]:
                output = self.show(*args, '--budget', str(budget))
                self.assertLessEqual(len(output.encode('utf-8')), budget)
                self.assertIn(knowledge.COVERAGE, output)
        all_sources = self.show('--sources', '--budget', '6000')
        self.assertIn('(reported)', all_sources)
        self.assertIn('107: end', all_sources)
        for number in range(1, 6):
            self.assertIn(f'Source {number}:', all_sources)
        focused = self.show('--source', '4', '--budget', '6000')
        self.assertNotIn('Synthetic summary', focused)
        self.assertNotIn('Source 1:', focused)
        self.assertIn('107: end', focused)
        self.assertEqual(ordinary, self.show())
        for args in [('--source', '0'), ('--source', '6'), ('--sources', '--source', '1'), ('--budget', '6000')]:
            self.show(*args, success=False)
        self.assertEqual(before, self.inventory())

    def test_clipped_heading_focused_continuation_and_help(self):
        text = '\n' * 103 + 'function M.write(value)\n' + ' value = value + 1\n' * 40 + 'end\n'
        self.put('originals/engine.lua', text)
        self.item['sources'][3]['sha256'] = knowledge.digest(text.encode())
        self.save()
        self.build()
        output = self.show('--source', '4', '--budget', '1000')
        self.assertIn('Resolved unit: Lua function, lines 104–145', output)
        self.assertIn('Displayed passage incomplete.', output)
        self.assertNotIn('complete supported unit', output)
        self.assertNotIn('--lines 200', output)
        command = 'stratum show evidence:fixture --source 4 --budget 16384'
        self.assertIn(command, output)
        complete = self.show(*command.split()[3:])
        self.assertIn('Displayed passage complete.', complete)
        self.assertIn('145: end', complete)
        help_text = self.cli(self.root, 'context_index', 'show', '--help', env=self.env)
        self.assertIn('1-based reference index', help_text)
        self.assertIn('UTF-8 bytes', help_text)
        self.assertIn('256–16384', help_text)
        self.assertIn('default: 2500', help_text)

    def test_current_and_historical_drift_withhold_originals(self):
        self.put('originals/engine.lua', 'function M.write()\n SECRET_CURRENT_BYTES()\nend\n')
        output = self.show('--source', '4')
        self.assertIn('Source changed', output)
        self.assertNotIn('SECRET_CURRENT_BYTES', output)
        self.build()
        output = self.show('--source', '4')
        self.assertIn('Authored pin mismatch', output)
        self.assertNotIn('SECRET_CURRENT_BYTES', output)
        self.assertIn('Source 5:', self.show('--sources', '--budget', '6000'))
        self.assertEqual(json.loads((self.root / 'context/knowledge/evidence.json').read_text()), self.item)

    def test_stale_record_taxonomy_and_missing_original(self):
        (self.root / 'originals/engine.lua').unlink()
        self.assertIn('Source missing', self.show('--source', '4'))
        self.put('context/knowledge/evidence.json', json.dumps(self.item) + '\n')
        output = self.show('--sources')
        self.assertIn('Catalog input changed', output)
        self.assertNotIn('104:', output)

    def test_single_selected_original_and_shared_verified_buffer(self):
        with patch.dict('os.environ', self.env, clear=True):
            with sqlite3.connect(self.root / 'context/reference.sqlite3') as db:
                real = knowledge.read_text
                with patch.object(knowledge, 'read_text', wraps=real) as reader:
                    knowledge.query(self.root, db, 'show', self.item['id'], 3, source=4)
                    paths = [str(call.args[0].relative_to(self.root)) for call in reader.call_args_list]
                    self.assertIn('originals/engine.lua', paths)
                    self.assertNotIn('originals/main.lua', paths)
                with patch.object(knowledge, 'read_text', wraps=real) as reader:
                    knowledge.query(self.root, db, 'show', self.item['id'], 3, sources=True, budget=6000)
                    paths = [str(call.args[0].relative_to(self.root)) for call in reader.call_args_list]
                    self.assertEqual(paths.count('originals/main.lua'), 1)

    def test_policy_gates_before_original_reads(self):
        for feature in ('exact_lookup', 'research_history', 'original_reads'):
            self.put('context/features.json', json.dumps({'schema_version': 1, 'switches': {feature: False}}))
            self.assertIn('Feature disabled', self.show('--sources', success=False))
            with patch.dict('os.environ', self.env, clear=True):
                with patch.object(knowledge, 'read_text', side_effect=AssertionError('read original')):
                    with sqlite3.connect(self.root / 'context/reference.sqlite3') as db:
                        with self.assertRaisesRegex(ValueError, 'Feature disabled'):
                            knowledge.query(self.root, db, 'show', self.item['id'], 3, sources=True)

    def test_anchor_decoding_containment_and_budget_diagnostics(self):
        for raw, anchor, diagnostic in [
                (b'other text\n', 'lost', 'Missing literal anchor'),
                (b'duplicate duplicate\n', 'duplicate', 'Ambiguous literal anchor'),
                (b'aaaa\n', 'aaa', 'Ambiguous literal anchor'),
                (b'anchor \xff\n', 'anchor', 'UTF-8 decoding problem')]:
            (self.root / 'originals/raw.txt').write_bytes(raw)
            ref = {'path': 'originals/raw.txt', 'anchor': anchor,
                   'sha256': knowledge.digest(raw), 'build_sha256': knowledge.digest(raw)}
            with patch.dict('os.environ', self.env, clear=True):
                metadata, lines = knowledge.source_passage(knowledge.SourceCheck(self.root), ref)
            self.assertIn(diagnostic, metadata)
            self.assertEqual(lines, [])
        ref['path'] = '../outside.txt'
        with patch.dict('os.environ', self.env, clear=True):
            self.assertIn('unverified', knowledge.source_passage(knowledge.SourceCheck(self.root), ref)[0])
        ref['path'] = 'originals/raw.txt'
        check = knowledge.SourceCheck(self.root)
        check.remaining = 1
        with patch.dict('os.environ', self.env, clear=True):
            self.assertIn('unverified', knowledge.source_passage(check, ref)[0])

    def test_multibyte_long_locators_lines_and_continuation(self):
        # A real long path, not a fabricated command containing a truncated locator.
        path = 'originals/' + '/'.join(['long' * 40] * 4) + '/source.txt'
        self.put(path, 'anchor ' + '雪' * 12000 + '\n')
        self.item['sources'][0] = {'path': path, 'anchor': 'anchor ' + '雪' * 100,
                                  'sha256': knowledge.digest((self.root / path).read_bytes())}
        self.save()
        self.build()
        for budget in [256, 500, 1000, 2500, 16384]:
            output = self.show('--sources', '--budget', str(budget))
            self.assertLessEqual(len(output.encode('utf-8')), budget)
            self.assertTrue('omitted' in output or 'clipped' in output)
            focused = self.show('--source', '1', '--budget', str(budget))
            self.assertLessEqual(len(focused.encode('utf-8')), budget)
        output = self.show('--sources', '--budget', '256')
        self.assertIn('--source 1 --budget 16384', output)
        self.assertIn('line truncated', self.show('--source', '1', '--budget', '16384'))

    def test_unsupported_selection_and_unreadable_original(self):
        with patch.dict('os.environ', self.env, clear=True):
            with patch.object(knowledge, 'read_text', side_effect=AssertionError('read original')):
                for kwargs, target in [({'sources': True}, 'finding:fixture'),
                                       ({'sources': True, 'source': 1}, self.item['id'])]:
                    with self.assertRaises(ValueError):
                        knowledge.query(self.root, None, 'show', target, 3, **kwargs)
            ref = dict(self.item['sources'][0], build_sha256=self.item['sources'][0]['sha256'])
            with patch.object(knowledge, 'read_text', side_effect=PermissionError('unreadable')):
                message, lines = knowledge.source_passage(knowledge.SourceCheck(self.root), ref)
            self.assertIn('unverified', message)
            self.assertEqual(lines, [])
        error = self.cli(self.root, 'context_index', 'show', 'finding:fixture', '--sources',
                         env=self.env, success=False)
        self.assertIn('evidence ID', error)

    def test_aggregate_allowance_is_shared(self):
        check = knowledge.SourceCheck(self.root)
        check.remaining = 30
        refs = self.item['sources']
        with patch.dict('os.environ', self.env, clear=True):
            self.assertEqual(check.status(refs[0]['path'], refs[0]['sha256']), 'verified')
            remaining = check.remaining
            self.assertEqual(check.status(refs[0]['path'], refs[0]['sha256']), 'verified')
            self.assertEqual(check.remaining, remaining)
            self.assertEqual(check.status(refs[1]['path'], refs[1]['sha256']), 'unverified')

    def test_stale_taxonomy_is_bounded(self):
        path = self.root / 'context/knowledge/taxonomy.json'
        path.write_text(path.read_text() + '\n')
        output = self.show('--sources', '--budget', '256')
        self.assertIn('Catalog input changed', output)
        self.assertLessEqual(len(output.encode('utf-8')), 256)


if __name__ == '__main__':
    unittest.main()
