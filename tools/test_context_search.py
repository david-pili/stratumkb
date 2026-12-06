"""Unit tests for query normalization, filtering, source checks, and rendering in context_search."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from stratumkb import context_knowledge as knowledge
from stratumkb import context_search as search_mod
from stratumkb import context_tooldocs as tooldocs
from stratumkb.context_paths import checkout_environment


ROOT = Path(__file__).resolve().parents[1]


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class SearchNormalizationTests(unittest.TestCase):
    def test_extract_terms_and_build_fts_query(self):
        cases = [
            ('benchUi.recent', ['benchUi.recent'], '"benchUi.recent"'),
            ('CvarStore::recordRecent', ['CvarStore::recordRecent'], '"CvarStore::recordRecent"'),
            ('service:onRecord', ['service:onRecord'], '"service:onRecord"'),
            ('journal.entries', ['journal.entries'], '"journal.entries"'),
            ('foo->bar', ['foo->bar'], '"foo->bar"'),
            ('foo . bar', ['foo', 'bar'], '"foo" AND "bar"'),
            ('.hidden', ['hidden'], '"hidden"'),
            ('a.b c::d', ['a.b', 'c::d'], '"a.b" AND "c::d"'),
            ('ns::cls.method->field:sub', ['ns::cls.method->field:sub'], '"ns::cls.method->field:sub"'),
        ]
        for raw, expected_terms, expected_expr in cases:
            with self.subTest(raw=raw):
                self.assertEqual(search_mod.extract_terms(raw), expected_terms)
                expr, terms = search_mod.build_fts_query(raw)
                self.assertEqual(terms, expected_terms)
                self.assertEqual(expr, expected_expr)

    def test_punctuation_only_and_empty_queries_raise_value_error(self):
        for raw in ('', '   ', '..', '::', '->', '.:->', '""', '---'):
            with self.subTest(raw=raw):
                self.assertEqual(search_mod.extract_terms(raw), [])
                with self.assertRaisesRegex(ValueError, 'Enter search terms'):
                    search_mod.build_fts_query(raw)

    def test_select_matching_line_preferences_and_fallbacks(self):
        body = '\n'.join([
            'header line',
            'only alpha here',
            'BETA and alpha together',
            'only beta here',
        ])
        self.assertEqual(
            search_mod.select_matching_line(body, ['alpha', 'beta'], 10),
            (12, 'BETA and alpha together', 2),
        )
        self.assertEqual(
            search_mod.select_matching_line(body, ['alpha', 'missing'], 10),
            (11, 'only alpha here', 1),
        )
        self.assertEqual(
            search_mod.select_matching_line(body, ['absent'], 10),
            (10, 'header line', 0),
        )
        self.assertEqual(
            search_mod.select_matching_line('', ['alpha'], 5),
            (5, '', 0),
        )
        qualified_body = '\n'.join([
            '// benchUi comment only',
            '// benchUi and recent separately',
            'auto x = benchUi.recent;',
        ])
        self.assertEqual(
            search_mod.select_matching_line(qualified_body, ['benchUi.recent'], 1),
            (3, 'auto x = benchUi.recent;', 2),
        )
        subtoken_body = '\n'.join([
            '// unrelated',
            'auto x = benchUi->recent;',
        ])
        self.assertEqual(
            search_mod.select_matching_line(subtoken_body, ['benchUi.recent'], 1),
            (2, 'auto x = benchUi->recent;', 1),
        )


class RunSearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'knowledge'
        self.source = self.base / 'source'
        (self.root / 'context').mkdir(parents=True)
        (self.root / 'docs').mkdir(parents=True)
        self.source.mkdir(parents=True)
        self.env = patch.dict(os.environ, checkout_environment(self.source), clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def _create_db(self, rows, *, external_hashes=None, knowledge_rows=()):
        db_path = self.root / 'context/reference.sqlite3'
        conn = sqlite3.connect(db_path)
        self.addCleanup(conn.close)
        conn.execute(
            'CREATE VIRTUAL TABLE search USING fts5('
            'kind UNINDEXED,title,path UNINDEXED,line UNINDEXED,body, tokenize="unicode61")'
        )
        conn.execute('CREATE TABLE knowledge(id TEXT PRIMARY KEY, path TEXT, sha256 TEXT, body TEXT)')
        conn.execute('CREATE TABLE snapshot(manifest_sha256 TEXT NOT NULL)')
        for row in rows:
            conn.execute('INSERT INTO search VALUES(?,?,?,?,?)', row)
        for krow in knowledge_rows:
            conn.execute('INSERT INTO knowledge VALUES(?,?,?,?)', krow)
        inputs = []
        for path, sha in sorted((external_hashes or {}).items()):
            inputs.append({'path': path, 'sha256': sha, 'bytes': 0})
        manifest = {'profile': 'engineering', 'inputs': inputs, 'search_chunks': len(rows), 'sidecars': {}}
        raw_manifest = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')
        (self.root / 'context/sources.json').write_bytes(raw_manifest)
        conn.execute('INSERT INTO snapshot VALUES (?)', (_digest(raw_manifest),))
        conn.commit()
        return conn

    def test_qualified_identifier_fts_queries(self):
        conn = self._create_db([
            ('source', 'Overlay', 'docs/overlay.cpp', 1, 'if (benchUi.recent) {\n  CvarStore::recordRecent(x);\n}'),
            ('source', 'Service', 'docs/service.ts', 10, 'service:onRecord(journal.entries);\nfoo->bar = 1;'),
            ('doc', 'Separated', 'docs/sep.md', 1, 'foo is far from bar'),
        ])
        for query, expected_path in (
            ('benchUi.recent', 'docs/overlay.cpp'),
            ('CvarStore::recordRecent', 'docs/overlay.cpp'),
            ('service:onRecord', 'docs/service.ts'),
            ('journal.entries', 'docs/service.ts'),
            ('foo->bar', 'docs/service.ts'),
        ):
            with self.subTest(query=query):
                lines, matched = search_mod.run_search(self.root, conn, query, compact=True)
                self.assertTrue(matched)
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith(f'{expected_path}:'))

        lines, matched = search_mod.run_search(self.root, conn, 'foo . bar', compact=True)
        self.assertTrue(matched)
        paths = {line.split(':', 1)[0] for line in lines}
        self.assertEqual(paths, {'docs/service.ts', 'docs/sep.md'})

    def test_path_prefix_filtering_literal_underscores_and_percents(self):
        conn = self._create_db([
            ('doc', 'Literal', 'docs/my_guide%1/intro.md', 1, 'target token here'),
            ('doc', 'UnderscoreWildcardTrap', 'docs/myXguide%1/intro.md', 1, 'target token here'),
            ('doc', 'PercentWildcardTrap', 'docs/my_guideABC1/intro.md', 1, 'target token here'),
            ('doc', 'Other', 'docs/other/intro.md', 1, 'target token here'),
        ])
        with self.assertRaises(ValueError):
            search_mod.run_search(self.root, conn, 'target', path_prefix='')

        lines, matched = search_mod.run_search(
            self.root, conn, 'target', path_prefix='docs/my_guide%1/', limit=1, files_only=True
        )
        self.assertTrue(matched)
        self.assertEqual(lines, ['docs/my_guide%1/intro.md'])

        # Case-sensitive prefix check
        lines, matched = search_mod.run_search(
            self.root, conn, 'target', path_prefix='docs/MY_guide%1/', files_only=True
        )
        self.assertFalse(matched)
        self.assertEqual(lines, [])

    def test_files_only_dedup_limit_external_source_check_and_budget(self):
        (self.source / 'src').mkdir(parents=True)
        changed_file = self.source / 'src/changed.py'
        changed_file.write_text('current changed content\n', encoding='utf-8')
        ok1 = self.source / 'src/ok1.py'
        ok1_bytes = ('# ' + ('a' * 1499990) + '\nneedle_hit_one\n').encode('utf-8')
        ok1.write_bytes(ok1_bytes)
        ok2 = self.source / 'src/ok2.py'
        ok2_bytes = ('# ' + ('b' * 1499990) + '\nneedle_hit_two\n').encode('utf-8')
        ok2.write_bytes(ok2_bytes)

        conn = self._create_db(
            [
                ('source', 'Changed', 'source/src/changed.py', 1, 'needle_hit chunk 1'),
                ('source', 'Changed', 'source/src/changed.py', 20, 'needle_hit chunk 2'),
                ('source', 'Ok1', 'source/src/ok1.py', 1, 'needle_hit chunk 1'),
                ('source', 'Ok1', 'source/src/ok1.py', 2, 'needle_hit chunk 2'),
                ('source', 'Ok2', 'source/src/ok2.py', 1, 'needle_hit chunk 1'),
            ],
            external_hashes={
                'source/src/changed.py': _digest(b'stale hash'),
                'source/src/ok1.py': _digest(ok1_bytes),
                'source/src/ok2.py': _digest(ok2_bytes),
            },
        )
        # With limit=1: changed.py emits ONE deduplicated notice and is skipped; ok1.py is verified and emitted;
        # loop breaks before ok2.py so the 2 MiB SourceCheck budget is NOT exhausted past --limit.
        lines, matched = search_mod.run_search(
            self.root, conn, 'needle_hit', limit=1, files_only=True
        )
        self.assertTrue(matched)
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], f'Source changed [source/src/changed.py]. {knowledge.REBUILD}')
        self.assertEqual(lines[1], 'source/src/ok1.py')

        # With limit=2: reading both ok1.py (~1.5 MB) and ok2.py (~1.5 MB) exceeds 2 MiB budget on ok2.py.
        lines2, matched2 = search_mod.run_search(
            self.root, conn, 'needle_hit', limit=2, files_only=True
        )
        self.assertTrue(matched2)
        self.assertEqual(lines2[1], 'source/src/ok1.py')
        self.assertEqual(lines2[2], f'Source unverified [source/src/ok2.py]. {knowledge.REBUILD}')

    def test_compact_and_context_lines_formatting_and_cvar_em_dash(self):
        long_line = 'prefix ' + ('x' * 200) + ' needle'
        conn = self._create_db([
            ('source', 'Overlay', 'docs/overlay.cpp', 10, 'line10\nline11 needle alpha\nline12\nline13'),
            ('doc', 'EmptyMatchFallback', 'docs/empty.md', 1, '   \n   '),
            ('doc', 'LongLine', 'docs/long.md', 5, long_line),
            ('cvar', 'r.Test.Needle', 'reference/cvars/cvar-cache.tsv', 42, 'Help text about needle\tand\nmore'),
        ])
        compact_lines, matched = search_mod.run_search(
            self.root, conn, 'needle', compact=True, chars=850
        )
        self.assertTrue(matched)
        self.assertTrue(all('\n' not in line for line in compact_lines))
        self.assertIn('docs/overlay.cpp:11 [source] line11 needle alpha', compact_lines)
        self.assertIn('reference/cvars/cvar-cache.tsv:42 [cvar] r.Test.Needle — Help text about needle and more', compact_lines)
        clipped = [line for line in compact_lines if line.startswith('docs/long.md:5')][0]
        summary_part = clipped.split(' [doc] ', 1)[1]
        self.assertEqual(len(summary_part), 160)
        self.assertTrue(summary_part.endswith('...'))

        # Empty matched line falls back to title
        self.assertEqual(
            search_mod.format_compact('doc', 'MyTitle', 'docs/empty.md', 1, '', ['needle'], 160),
            'docs/empty.md:1 [doc] MyTitle',
        )

        # --context-lines formatting for source & cvar (never uses '=')
        ctx_lines, matched_ctx = search_mod.run_search(
            self.root, conn, 'needle', context_lines=1, chars=850
        )
        self.assertTrue(matched_ctx)
        self.assertIn(
            '[source] Overlay\ndocs/overlay.cpp:11\n10: line10\n11: line11 needle alpha\n12: line12\n',
            ctx_lines,
        )
        cvar_blocks = [b for b in ctx_lines if b.startswith('[cvar]')]
        self.assertEqual(len(cvar_blocks), 1)
        self.assertEqual(
            cvar_blocks[0],
            '[cvar] r.Test.Needle\nreference/cvars/cvar-cache.tsv:42\n42: r.Test.Needle — Help text about needle\tand\nmore\n',
        )
        self.assertNotIn('=', cvar_blocks[0])

        with self.assertRaises(ValueError):
            search_mod.run_search(self.root, conn, 'needle', context_lines=51)
        with self.assertRaises(ValueError):
            search_mod.run_search(self.root, conn, 'needle', context_lines=-1)

    def test_default_mode_external_check_and_feature_gates(self):
        (self.source / 'mod.py').write_text('def demo_hit():\n    return 1\n', encoding='utf-8')
        stale = self.source / 'stale.py'
        stale.write_text('changed content\n', encoding='utf-8')
        conn = self._create_db(
            [
                ('source', 'Mod', 'source/mod.py', 1, 'def demo_hit():\n    return 1'),
                ('source', 'Stale', 'source/stale.py', 1, 'demo_hit stale'),
                ('cvar', 'r.DemoHit', 'cache.tsv', 1, 'demo_hit cvar'),
                ('notes', 'Secret', 'context/knowledge/secret.json', 1, 'demo_hit history'),
            ],
            external_hashes={
                'source/mod.py': _digest((self.source / 'mod.py').read_bytes()),
                'source/stale.py': _digest(b'original'),
            },
            knowledge_rows=[
                ('evidence:secret', 'context/knowledge/secret.json', '', '{}'),
            ],
        )
        lines, matched = search_mod.run_search(
            self.root, conn, 'demo_hit', cvar_enabled=False, history_enabled=False
        )
        self.assertTrue(matched)
        joined = '\n'.join(lines)
        self.assertIn('[source] Mod\nsource/mod.py:1\n', joined)
        self.assertIn('[demo_hit]', joined)
        self.assertIn(f'Source changed [source/stale.py]. {knowledge.REBUILD}', lines)
        self.assertNotIn('demo_hit stale', joined)
        self.assertNotIn('r.DemoHit', joined)
        self.assertNotIn('Secret', joined)

        # Compact and context_lines modes must also withhold unverified external paths
        for mode_kwargs in ({'compact': True}, {'context_lines': 1}):
            mlines, _ = search_mod.run_search(self.root, conn, 'demo_hit', **mode_kwargs)
            mjoined = '\n'.join(mlines)
            self.assertIn(f'Source changed [source/stale.py]. {knowledge.REBUILD}', mlines)
            self.assertNotIn('demo_hit stale', mjoined)

        # No matches returns ([], False)
        none_lines, none_matched = search_mod.run_search(self.root, conn, 'nonexistent_xyz')
        self.assertFalse(none_matched)
        self.assertEqual(none_lines, [])

    def test_reject_domain_and_context_index_isolation_and_tooldocs(self):
        # Docstring coverage check on context_search.py
        rendered = tooldocs.render(ROOT)
        self.assertIn(b'## src/stratumkb/context_search.py', rendered)
        self.assertIn(b'### run_search', rendered)

        # RejectDomain + RejectContextIndex guard
        guard = """
import importlib.abc, sqlite3, sys
from pathlib import Path
forbidden = {
    'stratumkb.context_index',
    'stratumkb.context_unreal_engine', 'stratumkb.context_metadata',
    'stratumkb.context_subsystem', 'stratumkb.context_code_refs',
    'stratumkb.context_research_routes', 'stratumkb.consolidate_game_metadata',
}
class RejectDomain(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in forbidden:
            raise AssertionError('Forbidden import: ' + fullname)
sys.meta_path.insert(0, RejectDomain())
from stratumkb import context_search
conn = sqlite3.connect(':memory:')
conn.execute('CREATE VIRTUAL TABLE search USING fts5(kind UNINDEXED,title,path UNINDEXED,line UNINDEXED,body, tokenize="unicode61")')
conn.execute('INSERT INTO search VALUES(?,?,?,?,?)', ('source', 'T', 'docs/a.py', 1, 'benchUi.recent = 1'))
lines, matched = context_search.run_search(Path('.'), conn, 'benchUi.recent', compact=True)
assert matched and lines == ['docs/a.py:1 [source] benchUi.recent = 1'], (lines, matched)
assert forbidden.isdisjoint(sys.modules), forbidden.intersection(sys.modules)
"""
        env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'))
        result = subprocess.run(
            [sys.executable, '-c', guard],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
