"""End-to-end CLI integration tests for F1-F5 features in context_index."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from stratumkb import context_incremental as incremental
from stratumkb import context_knowledge as knowledge
from stratumkb import context_tooldocs as tooldocs
from stratumkb.context_paths import (
    KNOWLEDGE_ROOT_VARIABLE,
    PROFILE_VARIABLE,
    SOURCE_ROOT_VARIABLE,
    checkout_environment,
)
import test_context_demo as demo_checks


ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = str(ROOT / 'src')


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _snapshot_state(root: Path) -> dict:
    context_dir = root / 'context'
    state = {
        'sources.json': (context_dir / 'sources.json').read_bytes(),
        'docs-index.tsv': (context_dir / 'docs-index.tsv').read_bytes(),
        'source-map.tsv': (context_dir / 'source-map.tsv').read_bytes(),
        'has_cvar_prefixes': (context_dir / 'cvar-prefixes.tsv').is_file(),
    }
    if state['has_cvar_prefixes']:
        state['cvar-prefixes.tsv'] = (context_dir / 'cvar-prefixes.tsv').read_bytes()
    with closing(sqlite3.connect(context_dir / 'reference.sqlite3')) as conn:
        state['snapshot'] = conn.execute('SELECT manifest_sha256 FROM snapshot').fetchall()
        state['meta_files'] = conn.execute(
            'SELECT path, sha256, bytes, kind, doc_line, module_line FROM meta_files ORDER BY path'
        ).fetchall()
        state['knowledge'] = conn.execute(
            'SELECT id, path, sha256, body FROM knowledge ORDER BY id'
        ).fetchall()
        state['search'] = conn.execute(
            'SELECT kind, title, path, line, body FROM search ORDER BY path, CAST(line AS INTEGER)'
        ).fetchall()
        has_cvars = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'cvars'"
        ).fetchone()
        state['cvars'] = (
            conn.execute('SELECT name, origin, value, help, path, line FROM cvars ORDER BY line').fetchall()
            if has_cvars
            else None
        )
        state['bm25'] = {}
        for term in ('retry_delay', 'benchUi', 'OverlayHost', 'Nanite'):
            state['bm25'][term] = conn.execute(
                'SELECT kind, title, path, line, bm25(search) FROM search '
                'WHERE search MATCH ? ORDER BY bm25(search), path, CAST(line AS INTEGER)',
                (f'"{term}"',),
            ).fetchall()
    return state


class CliF1ToF5IntegrationTests(unittest.TestCase):
    """Verify F1-F5 end-to-end CLI contracts, profile isolation, and CWD independence."""

    demo_cli = demo_checks.DemoTests.cli

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='stratum-f1-f5-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.unrelated = self.base / 'unrelated_cwd'
        self.unrelated.mkdir()
        self.root = self.base / 'knowledge'
        self.source = self.base / 'source'
        self.source.mkdir()

    def put(self, base: Path, rel: str, text: str) -> Path:
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def run_stratum(self, *args, cwd=None, env=None, expected_code=0):
        merged_env = {**(env if env is not None else checkout_environment(self.source)), 'PYTHONPATH': SRC_PATH}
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

    def _setup_f1_catalog(self, source_count=55):
        self.put(
            self.root,
            'context/knowledge/taxonomy.json',
            json.dumps({
                'schema_version': 1,
                'domains': [{'id': 'rendering', 'label': 'Rendering'}],
                'mechanisms': [{'id': 'overlay', 'label': 'Overlay'}],
            }),
        )
        src_lines = [
            f'void overlay_rendering_cleanup_anchor_{i:02d}_implementation() {{ return; }}\n'
            for i in range(source_count)
        ]
        src_file = self.put(self.source, 'native/overlay.cpp', ''.join(src_lines))
        sha = _digest(src_file.read_bytes())
        self.put(self.root, 'context/workspace.json', json.dumps({'index_paths': ['source/native']}))

        evidence = {
            'schema_version': 1,
            'id': 'evidence:post-06-cleanup',
            'kind': 'observation',
            'mode': 'static',
            'title': 'Large cleanup evidence',
            'summary': 'Covers all anchored C++ helpers.',
            'scope': 'Synthetic C++ fixture.',
            'sources': [
                {
                    'path': 'source/native/overlay.cpp',
                    'anchor': f'void overlay_rendering_cleanup_anchor_{i:02d}_implementation()',
                    'sha256': sha,
                }
                for i in range(source_count)
            ],
        }
        ev_only = {
            'schema_version': 1,
            'id': 'evidence:history-only',
            'kind': 'observation',
            'mode': 'static',
            'title': 'History only evidence',
            'summary': 'Only exists as evidence.',
            'scope': 'Synthetic fixture.',
            'sources': [
                {
                    'path': 'source/native/overlay.cpp',
                    'anchor': 'void overlay_rendering_cleanup_anchor_00_implementation()',
                    'sha256': sha,
                }
            ],
        }
        cap = {
            'schema_version': 1,
            'id': 'capability:post-06-cleanup',
            'title': 'Post 06 cleanup capability',
            'summary': 'Capability sharing a slug with evidence:post-06-cleanup.',
            'scope': 'Synthetic fixture.',
            'domains': ['rendering'],
            'mechanisms': ['overlay'],
            'aliases': ['post cleanup'],
            'validation': 'static_observed',
            'evidence': [{'id': 'evidence:post-06-cleanup', 'role': 'support'}],
        }
        exp = {
            'schema_version': 1,
            'id': 'experiment:overlay-probe',
            'title': 'Overlay probe',
            'summary': 'Experimental check.',
            'scope': 'Synthetic fixture.',
            'claim': 'Overlay renders cleanly.',
            'target': 'FixtureTarget',
            'build': 'build-1',
            'procedure': ['Step 1'],
            'conditions': ['cond-a'],
            'result': 'Observed clean frame.',
            'outcome': 'positive',
            'originals': [
                {
                    'path': 'source/native/overlay.cpp',
                    'anchor': 'void overlay_rendering_cleanup_anchor_01_implementation()',
                    'sha256': sha,
                }
            ],
        }
        for name, item in (('ev', evidence), ('ev_only', ev_only), ('cap', cap), ('exp', exp)):
            self.put(self.root, f'context/knowledge/{name}.json', json.dumps(item))

    def test_f1_show_full_max_bytes_validation_and_slug_suggestions(self):
        self._setup_f1_catalog(source_count=55)
        env = checkout_environment(self.source)
        self.run_stratum('--knowledge-root', self.root, 'build', env=env)

        # Default show stays bounded to 2,500 bytes.
        default_res = self.run_stratum('show', 'evidence:post-06-cleanup', '--knowledge-root', self.root, env=env)
        self.assertLessEqual(len(default_res.stdout.encode('utf-8')), knowledge.OUTPUT_LIMIT)
        self.assertIn('Some entries omitted to fit the 2,500-byte limit.', default_res.stdout)
        self.assertNotIn('overlay_rendering_cleanup_anchor_54_implementation()', default_res.stdout)

        # --full disables truncation and prints all 55 sources.
        full_res = self.run_stratum('--knowledge-root', self.root, 'show', 'evidence:post-06-cleanup', '--full', env=env)
        self.assertGreater(len(full_res.stdout.encode('utf-8')), knowledge.OUTPUT_LIMIT)
        self.assertNotIn('Some entries omitted', full_res.stdout)
        for i in range(55):
            self.assertIn(f'overlay_rendering_cleanup_anchor_{i:02d}_implementation()', full_res.stdout)

        # --max-bytes supports values > 16384 (no MAX_PACKET ceiling) and tight caps >= 256.
        large_res = self.run_stratum('show', 'evidence:post-06-cleanup', '--max-bytes', '32768', '--knowledge-root', self.root, env=env)
        self.assertLessEqual(len(large_res.stdout.encode('utf-8')), 32768)
        self.assertNotIn('Some entries omitted', large_res.stdout)
        self.assertIn('overlay_rendering_cleanup_anchor_54_implementation()', large_res.stdout)

        huge_res = self.run_stratum('show', 'evidence:post-06-cleanup', '--max-bytes', '100000', '--knowledge-root', self.root, env=env)
        self.assertIn('overlay_rendering_cleanup_anchor_54_implementation()', huge_res.stdout)

        tight_res = self.run_stratum('show', 'evidence:post-06-cleanup', '--max-bytes', '512', '--knowledge-root', self.root, env=env)
        self.assertLessEqual(len(tight_res.stdout.encode('utf-8')), 512)
        self.assertIn('Some entries omitted to fit the 512-byte limit.', tight_res.stdout)

        # Invalid --max-bytes (< 256 or non-int) fails with exit 2.
        for bad in ('255', '0', '-10', 'notanint'):
            err = self.run_stratum('show', 'capability:post-06-cleanup', '--max-bytes', bad, '--knowledge-root', self.root, env=env, expected_code=2)
            self.assertIn('max-bytes must be at least 256 UTF-8 bytes', err.stderr)

        # Mutually exclusive selectors & --budget / non-evidence constraints preserved.
        for bad_args in (
            ('--full', '--max-bytes', '4096'),
            ('--full', '--sources'),
            ('--full', '--source', '1'),
            ('--max-bytes', '4096', '--sources'),
            ('--max-bytes', '4096', '--source', '1'),
            ('--sources', '--source', '1'),
            ('--budget', '1000'),
            ('--budget', '1000', '--full'),
            ('--budget', '1000', '--max-bytes', '4096'),
        ):
            self.run_stratum('show', 'evidence:post-06-cleanup', *bad_args, '--knowledge-root', self.root, env=env, expected_code=2)

        non_ev = self.run_stratum('show', 'capability:post-06-cleanup', '--sources', '--knowledge-root', self.root, env=env, expected_code=2)
        self.assertIn('source expansion requires an evidence ID', non_ev.stderr)

        # Prefix-agnostic slug suggestions (history enabled).
        slug_res = self.run_stratum('show', 'post-06-cleanup', '--full', '--knowledge-root', self.root, env=env)
        self.assertIn(
            "Unknown record ID 'post-06-cleanup'. Did you mean capability:post-06-cleanup, evidence:post-06-cleanup?",
            slug_res.stdout,
        )
        wrong_prefix = self.run_stratum('show', 'finding:overlay-probe', '--knowledge-root', self.root, env=env)
        self.assertIn('Did you mean experiment:overlay-probe?', wrong_prefix.stdout)

        # With research_history disabled: bare slug skips early gate, never leaks history IDs.
        self.put(self.root, 'context/features.json', json.dumps({'schema_version': 1, 'switches': {'research_history': False}}))
        bare_shared = self.run_stratum('show', 'post-06-cleanup', '--knowledge-root', self.root, env=env)
        self.assertIn('Did you mean capability:post-06-cleanup?', bare_shared.stdout)
        self.assertNotIn('evidence:post-06-cleanup', bare_shared.stdout)

        bare_hist = self.run_stratum('show', 'history-only', '--knowledge-root', self.root, env=env)
        self.assertIn('Unknown record ID. Use goal to find stable catalog IDs.', bare_hist.stdout)
        self.assertNotIn('evidence:', bare_hist.stdout)

        explicit_hist = self.run_stratum('show', 'evidence:history-only', '--knowledge-root', self.root, env=env, expected_code=1)
        self.assertIn('Feature disabled: research_history', explicit_hist.stderr)

        # RejectDomain check in engineering profile.
        self.demo_cli(self.root, 'context_index', 'show', 'capability:post-06-cleanup', '--full', env=env)

    def test_f2_search_identifiers_modes_path_refresh_and_gates(self):
        self.put(self.root, 'docs/my_guide%1/intro.md', '# Intro\nbenchUi.recent and service:onRecord here.\n')
        self.put(self.root, 'docs/myXguide%1/trap.md', '# Trap\nbenchUi.recent wildcard trap.\n')
        self.put(self.root, 'docs/other/extra.md', '# Extra\njournal.entries in docs.\n')
        self.put(
            self.source,
            'native/overlay.cpp',
            'void init() {\n'
            '  if (benchUi.recent) {\n'
            '    CvarStore::recordRecent(journal.entries);\n'
            '    foo->bar = 1;\n'
            '  }\n'
            '}\n',
        )
        self.put(self.source, 'native/other.cpp', 'void other() {\n  service:onRecord();\n}\n')
        self.put(self.root, 'context/workspace.json', json.dumps({'index_paths': ['docs', 'source/native']}))

        env = checkout_environment(self.source)
        self.run_stratum('build', '--knowledge-root', self.root, env=env)

        # Qualified identifier queries via CLI.
        for query, expected in (
            ('benchUi.recent', 'source/native/overlay.cpp:2'),
            ('CvarStore::recordRecent', 'source/native/overlay.cpp:3'),
            ('service:onRecord', 'docs/my_guide%1/intro.md:2'),
            ('journal.entries', 'source/native/overlay.cpp:3'),
            ('foo->bar', 'source/native/overlay.cpp:4'),
        ):
            with self.subTest(query=query):
                res = self.run_stratum('search', query, '--compact', '--knowledge-root', self.root, env=env)
                self.assertIn(expected, res.stdout)

        # Punctuation-only / empty queries exit 1 with Enter search terms.
        for empty_q in ('', '   ', '..', '::'):
            res = self.run_stratum('search', empty_q, '--knowledge-root', self.root, env=env, expected_code=1)
            self.assertIn('Enter search terms', res.stderr)
        arrow_res = self.run_stratum('--knowledge-root', self.root, 'search', '--', '->', env=env, expected_code=1)
        self.assertIn('Enter search terms', arrow_res.stderr)

        # No matches exits 0 cleanly.
        miss = self.run_stratum('search', 'totally_missing_identifier_xyz', '--compact', '--knowledge-root', self.root, env=env)
        self.assertIn('No matches.', miss.stdout)

        # --path literal prefix filtering (no SQL LIKE wildcard expansion) and empty rejection.
        path_res = self.run_stratum(
            'search', 'benchUi.recent', '--path', 'docs/my_guide%1/', '--files-only', '--limit', '1',
            '--knowledge-root', self.root, env=env,
        )
        self.assertEqual(path_res.stdout.strip().splitlines(), ['docs/my_guide%1/intro.md'])

        empty_path = self.run_stratum('search', 'benchUi.recent', '--path', '', '--knowledge-root', self.root, env=env, expected_code=2)
        self.assertIn('--path must not be empty', empty_path.stderr)

        # --files-only deduplication across multiple hits in same file + limit.
        files_res = self.run_stratum('search', 'benchUi.recent', '--files-only', '--limit', '2', '--knowledge-root', self.root, env=env)
        lines = files_res.stdout.strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(lines), len(set(lines)))

        # --context-lines N formatting and bounds check.
        ctx_res = self.run_stratum(
            'search', 'CvarStore::recordRecent', '--context-lines', '1', '--knowledge-root', self.root, env=env
        )
        self.assertIn('source/native/overlay.cpp:3', ctx_res.stdout)
        self.assertIn('2:   if (benchUi.recent) {', ctx_res.stdout)
        self.assertIn('3:     CvarStore::recordRecent(journal.entries);', ctx_res.stdout)
        self.assertIn('4:     foo->bar = 1;', ctx_res.stdout)

        for bad_n in ('-1', '51', 'abc'):
            self.run_stratum('search', 'benchUi.recent', '--context-lines', bad_n, '--knowledge-root', self.root, env=env, expected_code=2)

        # Mutually exclusive modes fail with exit 2.
        for bad_pair in (
            ('--files-only', '--compact'),
            ('--files-only', '--context-lines', '1'),
            ('--compact', '--context-lines', '1'),
        ):
            self.run_stratum('search', 'benchUi.recent', *bad_pair, '--knowledge-root', self.root, env=env, expected_code=2)

        # --refresh updates index before searching, without prior build.
        self.put(self.source, 'native/new_hook.cpp', 'void newRefreshTarget() { refresh_unique_token(); }\n')
        no_refresh = self.run_stratum('search', 'refresh_unique_token', '--compact', '--knowledge-root', self.root, env=env)
        self.assertIn('No matches.', no_refresh.stdout)

        with_refresh = self.run_stratum(
            'search', 'refresh_unique_token', '--compact', '--refresh', '--knowledge-root', self.root, env=env
        )
        self.assertIn('source/native/new_hook.cpp:1 [source]', with_refresh.stdout)
        # Check is fresh after --refresh!
        self.assertIn('Fresh:', self.run_stratum('check', '--knowledge-root', self.root, env=env).stdout)

        # --refresh must respect lexical_search gate BEFORE building when index does not exist.
        bare_kb = self.base / 'gated_kb'
        self.put(bare_kb, 'docs/a.md', '# A\nsecret_gate_token\n')
        self.put(bare_kb, 'context/features.json', json.dumps({'schema_version': 1, 'switches': {'lexical_search': False}}))
        gated_res = self.run_stratum('search', 'secret_gate_token', '--refresh', '--knowledge-root', bare_kb, env=env, expected_code=1)
        self.assertIn('Feature disabled: lexical_search', gated_res.stderr)
        self.assertFalse((bare_kb / 'context/reference.sqlite3').exists())

        # --refresh on a fresh KB with no existing index builds and searches cleanly.
        fresh_kb = self.base / 'fresh_kb'
        self.put(fresh_kb, 'docs/a.md', '# A\nfresh_refresh_token\n')
        fresh_res = self.run_stratum('search', 'fresh_refresh_token', '--refresh', '--compact', '--knowledge-root', fresh_kb, env=env)
        self.assertIn('docs/a.md:2 [doc]', fresh_res.stdout)

        # Legacy CVar formatting in --compact and --context-lines.
        legacy_kb = self.base / 'legacy_kb'
        mods = self.base / 'legacy_mods'
        (mods / 'projects/FSRPanelOverlay').mkdir(parents=True)
        self.put(legacy_kb, 'reference/cvars/cvar-cache.tsv', 'r.Test.Compact\tfixture\t1\tCompact cvar help text\n')
        self.put(
            legacy_kb,
            'context/knowledge/taxonomy.json',
            json.dumps({'schema_version': 1, 'domains': [{'id': 'd', 'label': 'D'}], 'mechanisms': [{'id': 'm', 'label': 'M'}]}),
        )
        legacy_env = checkout_environment(mods, legacy=True)
        self.run_stratum('build', '--knowledge-root', legacy_kb, env=legacy_env)
        cvar_compact = self.run_stratum('search', 'Compact', '--kind', 'cvar', '--compact', '--knowledge-root', legacy_kb, env=legacy_env)
        self.assertIn('reference/cvars/cvar-cache.tsv:1 [cvar] r.Test.Compact — Compact cvar help text', cvar_compact.stdout)
        cvar_ctx = self.run_stratum('search', 'Compact', '--kind', 'cvar', '--context-lines', '1', '--knowledge-root', legacy_kb, env=legacy_env)
        self.assertIn('1: r.Test.Compact — Compact cvar help text', cvar_ctx.stdout)
        self.assertNotIn('=', cvar_ctx.stdout)

    def test_f3_build_changed_equivalence_fallbacks_and_snapshot_cleanliness(self):
        # Engineering incremental vs full build equivalence.
        inc_kb = self.base / 'inc_kb'
        inc_src = self.base / 'inc_src'
        full_kb = self.base / 'full_kb'
        full_src = self.base / 'full_src'

        shutil.copytree(ROOT / 'src/stratumkb/resources/demo/knowledge/context/knowledge', inc_kb / 'context/knowledge')
        self.put(inc_kb, 'docs/guide.md', '# Guide\nInitial retry_delay guide.\n')
        self.put(inc_src, 'src/retry.py', 'def retry_delay(n):\n    return n\n')
        self.put(inc_src, 'src/old.cpp', 'struct OldStruct {};\n')
        self.put(inc_kb, 'context/workspace.json', json.dumps({'index_paths': ['docs', 'source/src']}))

        inc_env = checkout_environment(inc_src)
        # Missing index with `build --changed` falls back cleanly to full build.
        out1 = self.run_stratum('build', '--changed', '--knowledge-root', inc_kb, env=inc_env)
        self.assertIn('Indexed', out1.stdout)
        manifest = json.loads((inc_kb / 'context/sources.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['index_format'], incremental.INDEX_FORMAT)

        # Verify context/ contains only declared generated artifacts + workspace.json + knowledge/ (no lockfiles!).
        self.assertEqual(
            sorted(p.name for p in (inc_kb / 'context').iterdir()),
            ['docs-index.tsv', 'knowledge', 'reference.sqlite3', 'source-map.tsv', 'sources.json', 'workspace.json'],
        )

        # Mutate: modify, add, delete.
        self.put(inc_kb, 'docs/guide.md', '# Guide Updated\nUpdated benchUi.recent details.\n')
        self.put(inc_src, 'src/retry.py', 'class Retry:\n    pass\ndef retry_delay(n):\n    return min(n, 30)\n')
        (inc_src / 'src/old.cpp').unlink()
        self.put(inc_src, 'src/overlay.hpp', 'struct OverlayHost {\n};\n')

        shutil.copytree(inc_src, full_src)
        shutil.copytree(inc_kb / 'docs', full_kb / 'docs')
        shutil.copytree(inc_kb / 'context/knowledge', full_kb / 'context/knowledge')
        self.put(full_kb, 'context/workspace.json', (inc_kb / 'context/workspace.json').read_text(encoding='utf-8'))

        # Run incremental refresh via RejectDomain guard to ensure no domain module imports.
        self.demo_cli(inc_kb, 'context_index', 'build', '--changed', env=inc_env)
        full_env = checkout_environment(full_src)
        self.run_stratum('build', '--knowledge-root', full_kb, env=full_env)

        self.assertEqual(_snapshot_state(inc_kb), _snapshot_state(full_kb))

        # Fallbacks on corrupt sources.json, missing meta_files, wrong index_format, and profile switch.
        (inc_kb / 'context/sources.json').write_text('{bad json', encoding='utf-8')
        self.run_stratum('build', '--changed', '--knowledge-root', inc_kb, env=inc_env)
        self.assertIn('Fresh:', self.run_stratum('check', '--knowledge-root', inc_kb, env=inc_env).stdout)

        with closing(sqlite3.connect(inc_kb / 'context/reference.sqlite3')) as conn:
            conn.execute('DROP TABLE meta_files')
            conn.commit()
        self.run_stratum('build', '--changed', '--knowledge-root', inc_kb, env=inc_env)
        self.assertIn('Fresh:', self.run_stratum('check', '--knowledge-root', inc_kb, env=inc_env).stdout)

        # Legacy incremental build + profile switch back to engineering cleans up cvar-prefixes.tsv.
        leg_kb = self.base / 'leg_kb'
        leg_mods = self.base / 'leg_mods'
        shutil.copytree(ROOT / 'src/stratumkb/resources/demo/knowledge/context/knowledge', leg_kb / 'context/knowledge')
        self.put(leg_kb, 'reference/cvars/cvar-cache.tsv', 'r.Nanite.Test\tfixture\t1\tNanite test\n')
        self.put(leg_mods, 'projects/FSRPanelOverlay/source/overlay.cpp', 'struct CvarStore {};\n')
        leg_env = checkout_environment(leg_mods, legacy=True)
        self.run_stratum('build', '--knowledge-root', leg_kb, env=leg_env)
        self.assertTrue((leg_kb / 'context/cvar-prefixes.tsv').is_file())
        self.put(leg_kb, 'reference/cvars/cvar-cache.tsv', 'r.Nanite.Test\tfixture\t2\tNanite updated\nr.Lumen.New\tfixture\t1\tNew\n')
        self.run_stratum('build', '--changed', '--knowledge-root', leg_kb, env=leg_env)
        self.assertIn('Fresh:', self.run_stratum('check', '--knowledge-root', leg_kb, env=leg_env).stdout)

        # Switch profile via `build --changed` -> fallback removes cvar-prefixes.tsv.
        self.put(leg_kb, 'docs/eng.md', '# Eng\nEngineering doc.\n')
        self.put(leg_kb, 'context/workspace.json', json.dumps({'index_paths': ['docs']}))
        self.run_stratum('build', '--changed', '--knowledge-root', leg_kb, env=checkout_environment(None))
        self.assertFalse((leg_kb / 'context/cvar-prefixes.tsv').exists())
        self.assertIn('Fresh:', self.run_stratum('check', '--knowledge-root', leg_kb, env=checkout_environment(None)).stdout)

    def test_f5_check_exit_zero_on_stale_warn_only_and_cwd_independence(self):
        self.put(self.root, 'docs/guide.md', '# Guide\nInitial content.\n')
        env = checkout_environment(self.source)

        # Genuine missing-index error STILL exits 1 even with --exit-zero-on-stale / --warn-only.
        for flag in ('--exit-zero-on-stale', '--warn-only'):
            missing = self.run_stratum('check', flag, '--knowledge-root', self.root, env=env, expected_code=1)
            self.assertIn('Missing text index', missing.stderr)

        self.run_stratum('build', '--knowledge-root', self.root, env=env)
        # Fresh check returns 0 with and without flags.
        self.assertIn('Fresh:', self.run_stratum('check', '--knowledge-root', self.root, env=env).stdout)
        self.assertIn('Fresh:', self.run_stratum('check', '--exit-zero-on-stale', '--knowledge-root', self.root, env=env).stdout)
        self.assertIn('Fresh:', self.run_stratum('check', '--warn-only', '--knowledge-root', self.root, env=env).stdout)

        # Input staleness: default exits 1; --exit-zero-on-stale & --warn-only exit 0 and print STALE: to stdout.
        self.put(self.root, 'docs/guide.md', '# Guide\nModified content.\n')
        default_stale = self.run_stratum('check', '--knowledge-root', self.root, env=env, expected_code=1)
        self.assertIn('STALE: docs/guide.md', default_stale.stdout)

        for flag in ('--exit-zero-on-stale', '--warn-only'):
            warn_stale = self.run_stratum('check', flag, '--knowledge-root', self.root, env=env, expected_code=0)
            self.assertIn('STALE: docs/guide.md', warn_stale.stdout)

        # Sidecar / profile / manifest STALE ValueError: default exits 1; --exit-zero-on-stale / --warn-only exit 0.
        (self.root / 'context/docs-index.tsv').write_text('tampered\n', encoding='utf-8')
        default_sidecar = self.run_stratum('check', '--knowledge-root', self.root, env=env, expected_code=1)
        self.assertIn('STALE: sidecar/manifest mismatch', default_sidecar.stderr)
        for flag in ('--exit-zero-on-stale', '--warn-only'):
            warn_sidecar = self.run_stratum('check', flag, '--knowledge-root', self.root, env=env, expected_code=0)
            self.assertIn('STALE: sidecar/manifest mismatch', warn_sidecar.stdout)

        # Restore fresh state and test CWD-independent invocation across unrelated and source CWDs.
        self.run_stratum('build', '--changed', '--knowledge-root', self.root, env=env)
        env_with_root = {**env, KNOWLEDGE_ROOT_VARIABLE: str(self.root)}
        for cwd in (self.unrelated, self.source):
            self.run_stratum('check', '--exit-zero-on-stale', cwd=cwd, env=env_with_root)
            self.run_stratum('search', 'Modified', '--compact', cwd=cwd, env=env_with_root)
            self.run_stratum('--knowledge-root', self.root, 'search', 'Modified', '--files-only', cwd=cwd, env=env)
            self.run_stratum('search', 'Modified', '--context-lines', '0', f'--knowledge-root={self.root}', cwd=cwd, env=env)
            self.run_stratum('build', '--changed', '--knowledge-root', self.root, cwd=cwd, env=env)

    def test_tooldocs_coverage_includes_updated_context_index(self):
        rendered = tooldocs.render(ROOT)
        self.assertIn(b'## src/stratumkb/context_index.py', rendered)
        self.assertIn(b'### max_bytes_limit', rendered)
        self.assertIn(b'### context_lines_count', rendered)
        self.assertIn(b'### _build_full', rendered)


if __name__ == '__main__':
    unittest.main()
