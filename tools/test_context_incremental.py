"""Unit tests for incremental index building, compatibility fallbacks and build locking."""

from contextlib import closing, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from stratumkb import context_incremental as incremental
from stratumkb import context_knowledge as knowledge
from stratumkb.context_paths import PROFILE_VARIABLE, checkout_environment
from stratumkb.context_paths import legacy_profile, workspace_path

ROOT = Path(__file__).resolve().parents[1]


def _make_full_build(files_fn, require_inputs_fn, config_fn):
    """Build a test full-build callback matching the M6 stage_index contract."""

    def full_build(root, quiet=False):
        """Perform an unlocked full build populating meta_files and index_format."""
        root = Path(root)
        require_inputs_fn(root)
        legacy = legacy_profile()
        context_dir = root / 'context'
        context_dir.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=context_dir, prefix='.reference-', suffix='.sqlite3', delete=False
        ) as staged_db:
            temp = Path(staged_db.name)
        try:
            with tempfile.TemporaryDirectory(dir=context_dir, prefix='.context-build-') as directory:
                staging = Path(directory)
                with closing(sqlite3.connect(temp)) as conn:
                    if legacy:
                        from stratumkb.context_unreal_engine import (
                            CVAR_CACHE,
                            create_cvar_table,
                            cvar_prefixes,
                            index_cvars,
                        )
                        create_cvar_table(conn)
                    else:
                        CVAR_CACHE = None
                    conn.execute(
                        'CREATE VIRTUAL TABLE search USING fts5('
                        'kind UNINDEXED,title,path UNINDEXED,line UNINDEXED,body, tokenize="unicode61")'
                    )
                    conn.execute(incremental.META_TABLE_SQL)
                    manifest = []
                    docs = []
                    modules = []
                    cvcount = 0
                    config = None if legacy else config_fn(root)
                    for rel, path in files_fn(root, legacy, config):
                        raw = path.read_bytes()
                        sha = hashlib.sha256(raw).hexdigest()
                        manifest.append({'path': rel, 'bytes': len(raw), 'sha256': sha})
                        if legacy and rel == CVAR_CACHE:
                            cvcount = index_cvars(conn, raw.decode('utf-8-sig', errors='replace').splitlines())
                            conn.execute(
                                'INSERT INTO meta_files(path, sha256, bytes, kind, doc_line, module_line) '
                                'VALUES(?,?,?,?,?,?)',
                                (rel, sha, len(raw), 'cvar', None, None),
                            )
                            continue
                        _, doc_line, module_line = incremental.index_non_cvar_file(
                            conn, rel, path, raw, legacy=legacy
                        )
                        if doc_line is not None:
                            docs.append(doc_line)
                        if module_line is not None:
                            modules.append(module_line)
                    indexed = conn.execute('SELECT count(*) FROM search').fetchone()[0]
                    entries = {entry['path']: entry for entry in manifest}
                    if not legacy and config is not None:
                        entries[incremental.CONFIG] = {
                            'path': incremental.CONFIG,
                            'bytes': len(config),
                            'sha256': knowledge.digest(config),
                            'role': 'configuration',
                        }
                    for path, entry in knowledge.build_catalog(root, conn, entries).items():
                        if path in entries and entries[path]['sha256'] != entry['sha256']:
                            raise ValueError(f'Source changed during build: {path}')
                        entries[path] = entry
                    manifest = [entries[path] for path in sorted(entries)]
                    sidecars = {
                        'docs-index.tsv': (
                            'Title\tSource\tIntroduction excerpt (not a complete contract)\n'
                            + '\n'.join(docs)
                            + '\n'
                        ),
                        'source-map.tsv': (
                            'Source\tDeclared symbols and line numbers (heuristic)\n'
                            + '\n'.join(modules)
                            + '\n'
                        ),
                    }
                    if legacy:
                        sidecars['cvar-prefixes.tsv'] = cvar_prefixes(conn)
                    for name, content in sidecars.items():
                        (staging / name).write_bytes(content.encode('utf-8'))
                    metadata = {
                        'profile': 'unreal-engine' if legacy else 'engineering',
                        'index_format': incremental.INDEX_FORMAT,
                        'inputs': manifest,
                        **({'cvars': cvcount} if legacy else {}),
                        'search_chunks': indexed,
                        'sidecars': {
                            name: knowledge.digest(content.encode('utf-8'))
                            for name, content in sidecars.items()
                        },
                    }
                    marker = (json.dumps(metadata, indent=2) + '\n').encode('utf-8')
                    (staging / 'sources.json').write_bytes(marker)
                    conn.execute('CREATE TABLE snapshot(manifest_sha256 TEXT NOT NULL)')
                    conn.execute('INSERT INTO snapshot VALUES (?)', (knowledge.digest(marker),))
                    conn.commit()
                temp.replace(context_dir / 'reference.sqlite3')
                for name in (*sidecars, 'sources.json'):
                    (staging / name).replace(context_dir / name)
                if 'cvar-prefixes.tsv' not in sidecars:
                    (context_dir / 'cvar-prefixes.tsv').unlink(missing_ok=True)
        finally:
            temp.unlink(missing_ok=True)
        cvar_summary = f'{cvcount} CVars, ' if legacy else ''
        message = f'Indexed {len(manifest)} files, {cvar_summary}{len(docs)} docs, {indexed} searchable chunks.'
        if not quiet:
            print(message)
        return message

    return full_build


def _eng_require_inputs(root):
    """Engineering input check matching context_index.require_text_inputs."""
    if knowledge.inputs(root) and not (root / knowledge.TAXONOMY).is_file():
        raise ValueError(f'Missing text index inputs: {knowledge.TAXONOMY}')


def _eng_config(root):
    """Read context/workspace.json if present."""
    try:
        return workspace_path(root, incremental.CONFIG).read_bytes()
    except FileNotFoundError:
        return None


def _eng_files(root, legacy, config):
    """Discover configured engineering or legacy files."""
    if legacy:
        from stratumkb.context_unreal_engine import files as domain_files
        return sorted(domain_files(root).items())
    roots = json.loads(config)['index_paths'] if config is not None else (
        ['docs'] if (root / 'docs').is_dir() else []
    )
    found = {}
    allowed = (
        knowledge.TEXT_SUFFIXES
        | incremental.DOC_SUFFIXES
        | {'.' + suffix for suffix in incremental.SOURCE_SUFFIXES | {'toml', 'yaml', 'yml'}}
    ) - {'.log'}
    for logical in roots:
        base = workspace_path(root, logical)
        if base.is_file():
            found[logical] = base
            continue
        for directory, dirs, names in os.walk(base):
            parent = Path(directory)
            dirs[:] = sorted(name for name in dirs if not name.startswith('.') and name not in {'node_modules', '__pycache__'})
            for name in sorted(names):
                path = parent / name
                if name.startswith('.') or path.suffix.lower() not in allowed or not path.is_file():
                    continue
                rel = (Path(logical) / path.relative_to(base)).as_posix()
                found[rel] = workspace_path(root, rel)
    return sorted(found.items())


def _legacy_require_inputs(root):
    """Legacy input check requiring taxonomy and cvar-cache.tsv."""
    from stratumkb.context_unreal_engine import CVAR_CACHE
    needed = (knowledge.TAXONOMY, CVAR_CACHE)
    missing = [path for path in needed if not (root / path).is_file()]
    if missing:
        raise ValueError(f'Missing text index inputs: {", ".join(missing)}')


def _snapshot_state(root):
    """Read generated sidecars, manifest and SQLite tables for equivalence assertions."""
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
        for term in ('retry', 'OverlayHost', 'backoff', 'Nanite'):
            state['bm25'][term] = conn.execute(
                'SELECT kind, title, path, line, bm25(search) FROM search '
                'WHERE search MATCH ? ORDER BY bm25(search), path, CAST(line AS INTEGER)',
                (f'"{term}"',),
            ).fetchall()
    return state


class IncrementalHelpersTests(unittest.TestCase):
    def test_clean_and_classify_kind(self):
        self.assertEqual(incremental.clean('  hello\n\tworld  '), 'hello world')
        self.assertEqual(incremental.classify_kind('docs/a.md', '.md', legacy=False), 'doc')
        self.assertEqual(incremental.classify_kind('docs/a.MDX', '.MDX', legacy=False), 'doc')
        self.assertEqual(incremental.classify_kind('docs/a.rst', '.rst', legacy=False), 'doc')
        self.assertEqual(incremental.classify_kind('docs/a.adoc', '.adoc', legacy=False), 'doc')
        self.assertEqual(incremental.classify_kind('src/a.cpp', '.cpp', legacy=False), 'source')
        self.assertEqual(incremental.classify_kind('src/a.HPP', '.HPP', legacy=False), 'source')
        self.assertEqual(incremental.classify_kind('notes/a.txt', '.txt', legacy=False), 'notes')

        self.assertEqual(incremental.classify_kind('reference/ue4ss/docs/a.md', '.md', legacy=True), 'doc')
        self.assertEqual(incremental.classify_kind('mods/ue4ss/Docs/a.txt', '.txt', legacy=True), 'doc')
        self.assertEqual(incremental.classify_kind('reference/ue4ss/agent-guide/a.md', '.md', legacy=True), 'doc')
        self.assertEqual(incremental.classify_kind('reference/ue4ss/agent-guide/a.MD', '.MD', legacy=True), 'notes')
        self.assertEqual(incremental.classify_kind('research/panel-notes/design.md', '.md', legacy=True), 'notes')
        self.assertEqual(incremental.classify_kind('projects/FSRPanelOverlay/overlay.cpp', '.cpp', legacy=True), 'source')

    def test_extract_file_index_symbols_docs_and_chunks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cpp_path = root / 'overlay.hpp'
            cpp_raw = b'\xef\xbb\xbfstruct CvarStore {\n};\nclass OverlayHost {\n};\n'
            kind, doc_line, module_line, chunks = incremental.extract_file_index(
                'source/overlay.hpp', cpp_path, cpp_raw, legacy=False
            )
            self.assertEqual(kind, 'source')
            self.assertIsNone(doc_line)
            self.assertEqual(module_line, 'source/overlay.hpp\tCvarStore:1, OverlayHost:3')
            self.assertEqual(chunks, [('source', 'overlay', 'source/overlay.hpp', 1, 'struct CvarStore {\n};\nclass OverlayHost {\n};')])

            md_path = root / 'guide.md'
            lines = ['# Guide Title', '> quote', '- bullet', '| col |', '```', 'Intro   summary line.', 'l1', 'l2', '## Section Two', 'body2']
            md_raw = '\n'.join(lines).encode('utf-8')
            kind, doc_line, module_line, chunks = incremental.extract_file_index(
                'docs/guide.md', md_path, md_raw, legacy=False
            )
            self.assertEqual(kind, 'doc')
            self.assertEqual(doc_line, 'Guide Title\tdocs/guide.md\tIntro summary line.')
            self.assertIsNone(module_line)
            self.assertEqual(len(chunks), 2)
            self.assertEqual(chunks[0][3], 1)
            self.assertEqual(chunks[1][3], 9)
            self.assertEqual(chunks[1][4], '## Section Two\nbody2')

            empty_kind, empty_doc, empty_mod, empty_chunks = incremental.extract_file_index(
                'docs/empty.md', root / 'empty.md', b'', legacy=False
            )
            self.assertEqual(empty_kind, 'doc')
            self.assertEqual(empty_doc, 'empty\tdocs/empty.md\t')
            self.assertIsNone(empty_mod)
            self.assertEqual(empty_chunks, [])


class BuildLockTests(unittest.TestCase):
    def test_lock_lives_in_tempdir_and_serializes_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'workspace'
            (root / 'context').mkdir(parents=True)
            with incremental.build_lock(root) as lock_path:
                self.assertEqual(lock_path.parent, Path(tempfile.gettempdir()))
                self.assertTrue(lock_path.name.startswith('stratum-build-'))
                self.assertTrue(lock_path.name.endswith('.lock'))
                self.assertEqual(list((root / 'context').iterdir()), [])

                probe = (
                    'import fcntl, sys\n'
                    'from pathlib import Path\n'
                    'from stratumkb.context_incremental import build_lock\n'
                    'p = Path(sys.argv[1])\n'
                    'with p.open("a+") as h:\n'
                    '    try:\n'
                    '        fcntl.flock(h.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)\n'
                    '    except BlockingIOError:\n'
                    '        sys.exit(42)\n'
                    '    sys.exit(0)\n'
                )
                res = subprocess.run(
                    [sys.executable, '-c', probe, str(lock_path)],
                    env={**os.environ, 'PYTHONPATH': str(ROOT / 'src')},
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(res.returncode, 42, res.stdout + res.stderr)


class IncrementalBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.env_patch = patch.dict(os.environ, checkout_environment(None))
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def _populate_engineering_workspace(self, root: Path, source_dir: Path):
        shutil.copytree(
            ROOT / 'src/stratumkb/resources/demo/knowledge/context/knowledge',
            root / 'context/knowledge',
        )
        (root / 'docs').mkdir(parents=True, exist_ok=True)
        (root / 'docs/retry.md').write_text('# Retry Guide\nExponential backoff details.\n', encoding='utf-8')
        (root / 'docs/unchanged.md').write_text('# Unchanged\nStable documentation.\n', encoding='utf-8')
        (root / 'notes').mkdir(parents=True, exist_ok=True)
        (root / 'notes/scratch.txt').write_text('General operational note.\n', encoding='utf-8')
        (source_dir / 'src').mkdir(parents=True, exist_ok=True)
        (source_dir / 'src/retry.py').write_text(
            'def retry_delay(attempt):\n    return attempt\n', encoding='utf-8'
        )
        (source_dir / 'src/removed.cpp').write_text(
            'struct OldStruct {\n    int x;\n};\n', encoding='utf-8'
        )
        (root / 'context/workspace.json').write_text(
            json.dumps({'index_paths': ['docs', 'notes', 'source/src']}) + '\n',
            encoding='utf-8',
        )
        os.environ['STRATUMKB_SOURCE_ROOT'] = str(source_dir)

    def test_engineering_incremental_matches_full_build_across_add_modify_delete(self):
        inc_root = self.base / 'inc_knowledge'
        inc_src = self.base / 'inc_source'
        full_root = self.base / 'full_knowledge'
        full_src = self.base / 'full_source'
        self._populate_engineering_workspace(inc_root, inc_src)

        full_build = _make_full_build(_eng_files, _eng_require_inputs, _eng_config)
        buf = io.StringIO()
        with redirect_stdout(buf):
            msg = full_build(inc_root)
        self.assertEqual(msg, 'Indexed 7 files, 2 docs, 5 searchable chunks.')
        self.assertEqual(buf.getvalue().strip(), msg)

        # Mutate: modify doc, modify source, delete source, add doc + source + evidence record.
        (inc_root / 'docs/retry.md').write_text(
            '# Retry Policy Updated\nBackoff jitter and retry cap.\n', encoding='utf-8'
        )
        (inc_src / 'src/retry.py').write_text(
            'class RetryPolicy:\n    pass\ndef retry_delay(attempt, cap=30):\n    return min(cap, attempt)\n',
            encoding='utf-8',
        )
        (inc_src / 'src/removed.cpp').unlink()
        (inc_root / 'docs/added.rst').write_text('# Added RST\nNew deployment note.\n', encoding='utf-8')
        (inc_src / 'src/host.hpp').write_text('struct OverlayHost {\n};\n', encoding='utf-8')
        raw_retry = (inc_src / 'src/retry.py').read_bytes()
        evidence = {
            'schema_version': 1,
            'id': 'evidence:retry-check',
            'title': 'Retry check',
            'summary': 'Verify retry_delay.',
            'scope': 'Fixture.',
            'kind': 'observation',
            'mode': 'static',
            'sources': [{
                'path': 'source/src/retry.py',
                'anchor': 'def retry_delay',
                'sha256': hashlib.sha256(raw_retry).hexdigest(),
            }],
        }
        (inc_root / 'context/knowledge/retry.json').write_text(json.dumps(evidence), encoding='utf-8')

        # Copy mutated workspace inputs to full_root/full_src (excluding context outputs).
        shutil.copytree(inc_src, full_src)
        shutil.copytree(inc_root / 'docs', full_root / 'docs')
        shutil.copytree(inc_root / 'notes', full_root / 'notes')
        shutil.copytree(inc_root / 'context/knowledge', full_root / 'context/knowledge')
        (full_root / 'context/workspace.json').write_text(
            (inc_root / 'context/workspace.json').read_text(encoding='utf-8'), encoding='utf-8'
        )

        def fail_fallback(*args, **kwargs):
            raise AssertionError('Expected incremental update without fallback')

        out = io.StringIO()
        with redirect_stdout(out):
            inc_msg = incremental.build_changed(
                inc_root,
                files_fn=_eng_files,
                require_inputs_fn=_eng_require_inputs,
                config_fn=_eng_config,
                full_build_fn=fail_fallback,
                quiet=False,
            )
        self.assertEqual(out.getvalue().strip(), inc_msg)

        # Quiet mode must emit nothing.
        quiet_out = io.StringIO()
        with redirect_stdout(quiet_out):
            quiet_msg = incremental.build_changed(
                inc_root,
                files_fn=_eng_files,
                require_inputs_fn=_eng_require_inputs,
                config_fn=_eng_config,
                full_build_fn=fail_fallback,
                quiet=True,
            )
        self.assertEqual(quiet_out.getvalue(), '')
        self.assertEqual(quiet_msg, inc_msg)

        os.environ['STRATUMKB_SOURCE_ROOT'] = str(full_src)
        full_msg = full_build(full_root, quiet=True)
        self.assertEqual(inc_msg, full_msg)
        self.assertEqual(_snapshot_state(inc_root), _snapshot_state(full_root))

    def test_legacy_incremental_matches_full_build_including_cvar_updates(self):
        inc_root = self.base / 'legacy_inc_knowledge'
        inc_mods = self.base / 'legacy_inc_mods'
        full_root = self.base / 'legacy_full_knowledge'
        full_mods = self.base / 'legacy_full_mods'

        def setup_legacy(root: Path, mods: Path):
            shutil.copytree(
                ROOT / 'src/stratumkb/resources/demo/knowledge/context/knowledge',
                root / 'context/knowledge',
            )
            cvar_path = root / 'reference/cvars/cvar-cache.tsv'
            cvar_path.parent.mkdir(parents=True, exist_ok=True)
            cvar_path.write_text(
                'r.Nanite.Test\tfixture\t1\tNanite quality control\n'
                'x.Other\tfixture\t0\tOther control\n',
                encoding='utf-8',
            )
            doc = root / 'reference/ue4ss/docs/API.md'
            doc.parent.mkdir(parents=True, exist_ok=True)
            doc.write_text('# UE4SS API\nInitial API guide.\n', encoding='utf-8')
            cpp = mods / 'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/overlay.cpp'
            cpp.parent.mkdir(parents=True, exist_ok=True)
            cpp.write_text('class OverlayHost {\n};\n', encoding='utf-8')

        setup_legacy(inc_root, inc_mods)
        os.environ.pop('STRATUMKB_SOURCE_ROOT', None)
        os.environ[PROFILE_VARIABLE] = 'unreal-engine'
        os.environ['UNREAL_ENGINE_MODS_ROOT'] = str(inc_mods)

        full_build = _make_full_build(_eng_files, _legacy_require_inputs, _eng_config)
        full_build(inc_root, quiet=True)

        # Pass 1: modify cpp and add lua without touching CVar cache.
        (inc_mods / 'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/overlay.cpp').write_text(
            'class OverlayHost {\n};\nstruct CvarStore {\n};\n', encoding='utf-8'
        )
        lua = inc_mods / 'projects/FSRPanelOverlay/source/FSRPanelOverlay/Scripts/main.lua'
        lua.parent.mkdir(parents=True, exist_ok=True)
        lua.write_text('local function publishSnapshot()\nend\n', encoding='utf-8')

        def fail_fallback(*args, **kwargs):
            raise AssertionError('Expected legacy incremental refresh without fallback')

        msg1 = incremental.build_changed(
            inc_root,
            files_fn=_eng_files,
            require_inputs_fn=_legacy_require_inputs,
            config_fn=_eng_config,
            full_build_fn=fail_fallback,
            quiet=True,
        )

        # Pass 2: modify CVar cache (changing CVar count from 2 to 3) and verify full equivalence.
        (inc_root / 'reference/cvars/cvar-cache.tsv').write_text(
            'r.Nanite.Test\tfixture\t2\tUpdated Nanite control\n'
            'r.Nanite.Extra\tfixture\t1\tExtra Nanite control\n'
            'r.Lumen.Extra\tfixture\t0\tExtra Lumen control\n',
            encoding='utf-8',
        )
        msg2 = incremental.build_changed(
            inc_root,
            files_fn=_eng_files,
            require_inputs_fn=_legacy_require_inputs,
            config_fn=_eng_config,
            full_build_fn=fail_fallback,
            quiet=True,
        )

        shutil.copytree(inc_mods, full_mods)
        shutil.copytree(inc_root / 'reference', full_root / 'reference')
        shutil.copytree(inc_root / 'context/knowledge', full_root / 'context/knowledge')
        os.environ['UNREAL_ENGINE_MODS_ROOT'] = str(full_mods)
        full_msg = full_build(full_root, quiet=True)
        self.assertNotEqual(msg1, msg2)
        self.assertEqual(msg2, full_msg)
        self.assertEqual(_snapshot_state(inc_root), _snapshot_state(full_root))

    def test_compatibility_fallbacks_and_cvar_prefixes_cleanup(self):
        root = self.base / 'fallback_knowledge'
        src = self.base / 'fallback_source'
        self._populate_engineering_workspace(root, src)
        full_build = _make_full_build(_eng_files, _eng_require_inputs, _eng_config)

        def run_with_fallback_spy():
            calls = []

            def spy(r, quiet=False):
                calls.append((Path(r), quiet))
                return full_build(r, quiet=quiet)

            msg = incremental.build_changed(
                root,
                files_fn=_eng_files,
                require_inputs_fn=_eng_require_inputs,
                config_fn=_eng_config,
                full_build_fn=spy,
                quiet=True,
            )
            return calls, msg

        # 1. Missing index triggers fallback.
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        # Fresh second run uses incremental path without fallback.
        calls, _ = run_with_fallback_spy()
        self.assertEqual(calls, [])

        # Corrupt JSON & missing DB.
        (root / 'context/sources.json').write_text('{bad json', encoding='utf-8')
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        (root / 'context/reference.sqlite3').write_bytes(b'not sqlite')
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        # 2. Profile mismatch + stale cvar-prefixes.tsv cleanup.
        manifest_path = root / 'context/sources.json'
        data = json.loads(manifest_path.read_text(encoding='utf-8'))
        data['profile'] = 'unreal-engine'
        manifest_path.write_text(json.dumps(data), encoding='utf-8')
        (root / 'context/cvar-prefixes.tsv').write_text('Prefix\tCount\n', encoding='utf-8')
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)
        self.assertFalse((root / 'context/cvar-prefixes.tsv').exists())

        # 3. Missing or wrong index_format.
        for bad_format in (None, 0, 2, True, '1'):
            data = json.loads(manifest_path.read_text(encoding='utf-8'))
            if bad_format is None:
                data.pop('index_format')
            else:
                data['index_format'] = bad_format
            manifest_path.write_text(json.dumps(data), encoding='utf-8')
            with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
                conn.execute('DELETE FROM snapshot')
                conn.execute('INSERT INTO snapshot VALUES (?)', (knowledge.digest(manifest_path.read_bytes()),))
                conn.commit()
            calls, _ = run_with_fallback_spy()
            self.assertEqual(len(calls), 1, f'Expected fallback for index_format={bad_format!r}')

        # 4. Snapshot digest mismatch / missing snapshot table.
        with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
            conn.execute('DELETE FROM snapshot')
            conn.execute('INSERT INTO snapshot VALUES (?)', ('0' * 64,))
            conn.commit()
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
            conn.execute('DROP TABLE snapshot')
            conn.commit()
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        # 5. Missing meta_files table or search table.
        with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
            conn.execute('DROP TABLE meta_files')
            conn.commit()
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
            conn.execute('DROP TABLE search')
            conn.commit()
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        # 6. Missing or mismatched sidecar.
        (root / 'context/docs-index.tsv').unlink()
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        (root / 'context/source-map.tsv').write_text('tampered\n', encoding='utf-8')
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        data = json.loads(manifest_path.read_text(encoding='utf-8'))
        data['sidecars'].pop('docs-index.tsv')
        manifest_path.write_text(json.dumps(data), encoding='utf-8')
        with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
            conn.execute('DELETE FROM snapshot')
            conn.execute('INSERT INTO snapshot VALUES (?)', (knowledge.digest(manifest_path.read_bytes()),))
            conn.commit()
        calls, _ = run_with_fallback_spy()
        self.assertEqual(len(calls), 1)

        # Legacy missing cvars table triggers fallback.
        legacy_mods = self.base / 'fallback_mods'
        (legacy_mods / 'projects/FSRControlPanel').mkdir(parents=True)
        (root / 'reference/cvars').mkdir(parents=True)
        (root / 'reference/cvars/cvar-cache.tsv').write_text('r.Test\tfixture\t1\tTest CVar\n', encoding='utf-8')
        os.environ.pop('STRATUMKB_SOURCE_ROOT', None)
        os.environ[PROFILE_VARIABLE] = 'unreal-engine'
        os.environ['UNREAL_ENGINE_MODS_ROOT'] = str(legacy_mods)
        legacy_full = _make_full_build(_eng_files, _legacy_require_inputs, _eng_config)
        legacy_full(root, quiet=True)
        with closing(sqlite3.connect(root / 'context/reference.sqlite3')) as conn:
            conn.execute('DROP TABLE cvars')
            conn.commit()
        legacy_calls = []

        def legacy_spy(r, quiet=False):
            legacy_calls.append(Path(r))
            return legacy_full(r, quiet=quiet)

        incremental.build_changed(
            root,
            files_fn=_eng_files,
            require_inputs_fn=_legacy_require_inputs,
            config_fn=_eng_config,
            full_build_fn=legacy_spy,
            quiet=True,
        )
        self.assertEqual(len(legacy_calls), 1)

    def test_matches_context_index_stage_index_b09e044f(self):
        from stratumkb import context_index

        ref_root = self.base / 'ref_knowledge'
        ref_src = self.base / 'ref_source'
        inc_root = self.base / 'inc2_knowledge'
        inc_src = self.base / 'inc2_source'
        self._populate_engineering_workspace(ref_root, ref_src)
        # Add a multi-chunk markdown doc over 1,800 chars with ## headings and a lua file.
        long_doc = '# Long Spec\nIntro paragraph.\n' + '\n'.join(
            [f'line {i} ' + ('x' * 80) for i in range(25)] + ['## Second Heading', 'After split.']
        ) + '\n'
        (ref_root / 'docs/long.md').write_text(long_doc, encoding='utf-8')
        (ref_src / 'src/mod.lua').write_text('local function on_tick()\nend\nfunction global_fn()\nend\n', encoding='utf-8')
        shutil.copytree(ref_root, inc_root)
        shutil.copytree(ref_src, inc_src)

        os.environ['STRATUMKB_SOURCE_ROOT'] = str(ref_src)
        context_index.build(ref_root, quiet=True)
        os.environ['STRATUMKB_SOURCE_ROOT'] = str(inc_src)
        full_build = _make_full_build(_eng_files, _eng_require_inputs, _eng_config)
        full_build(inc_root, quiet=True)

        self.assertEqual(
            (inc_root / 'context/docs-index.tsv').read_bytes(),
            (ref_root / 'context/docs-index.tsv').read_bytes(),
        )
        self.assertEqual(
            (inc_root / 'context/source-map.tsv').read_bytes(),
            (ref_root / 'context/source-map.tsv').read_bytes(),
        )
        ref_manifest = json.loads((ref_root / 'context/sources.json').read_text(encoding='utf-8'))
        inc_manifest = json.loads((inc_root / 'context/sources.json').read_text(encoding='utf-8'))
        self.assertEqual(ref_manifest.get('index_format'), incremental.INDEX_FORMAT)
        self.assertEqual(inc_manifest.get('index_format'), incremental.INDEX_FORMAT)
        self.assertEqual(inc_manifest, ref_manifest)
        self.assertEqual(_snapshot_state(inc_root), _snapshot_state(ref_root))

    def test_mid_build_conflict_preserves_live_index_and_leaves_no_temp_files(self):
        root = self.base / 'conflict_knowledge'
        src = self.base / 'conflict_source'
        self._populate_engineering_workspace(root, src)
        full_build = _make_full_build(_eng_files, _eng_require_inputs, _eng_config)
        full_build(root, quiet=True)
        before = _snapshot_state(root)

        def fake_catalog(r, conn, entries):
            return {'docs/retry.md': {'path': 'docs/retry.md', 'sha256': 'f' * 64, 'bytes': 1, 'role': 'citation'}}

        with patch.object(knowledge, 'build_catalog', side_effect=fake_catalog):
            with self.assertRaisesRegex(ValueError, 'Source changed during build: docs/retry.md'):
                incremental.build_changed(
                    root,
                    files_fn=_eng_files,
                    require_inputs_fn=_eng_require_inputs,
                    config_fn=_eng_config,
                    full_build_fn=lambda *a, **kw: None,
                    quiet=True,
                )
        self.assertEqual(_snapshot_state(root), before)
        context_names = sorted(p.name for p in (root / 'context').iterdir())
        self.assertEqual(
            context_names,
            ['docs-index.tsv', 'knowledge', 'reference.sqlite3', 'source-map.tsv', 'sources.json', 'workspace.json'],
        )

    def test_engineering_never_imports_domain_or_context_index(self):
        root = self.base / 'reject_knowledge'
        src = self.base / 'reject_source'
        self._populate_engineering_workspace(root, src)
        script = """
import importlib.abc, os, sys
from pathlib import Path
domain = {
    'stratumkb.context_index',
    'stratumkb.context_unreal_engine',
    'stratumkb.context_metadata',
    'stratumkb.context_subsystem',
    'stratumkb.context_code_refs',
    'stratumkb.context_research_routes',
    'stratumkb.consolidate_game_metadata',
}
class RejectDomain(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in domain:
            raise AssertionError('Forbidden import: ' + fullname)
sys.meta_path.insert(0, RejectDomain())
from stratumkb import context_incremental as inc
from test_context_incremental import _eng_files, _eng_require_inputs, _eng_config, _make_full_build
root = Path(sys.argv[1])
full_build = _make_full_build(_eng_files, _eng_require_inputs, _eng_config)
inc.build_changed(root, files_fn=_eng_files, require_inputs_fn=_eng_require_inputs,
                  config_fn=_eng_config, full_build_fn=full_build, quiet=True)
(root / 'docs/extra.md').write_text('# Extra\\nAdded doc.\\n', encoding='utf-8')
inc.build_changed(root, files_fn=_eng_files, require_inputs_fn=_eng_require_inputs,
                  config_fn=_eng_config, full_build_fn=lambda *a, **kw: (_ for _ in ()).throw(AssertionError('no fallback')),
                  quiet=True)
assert domain.isdisjoint(sys.modules), domain.intersection(sys.modules)
"""
        env = {
            **checkout_environment(src),
            'PYTHONPATH': f"{ROOT / 'src'}{os.pathsep}{ROOT / 'tools'}",
        }
        res = subprocess.run(
            [sys.executable, '-c', script, str(root)],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


if __name__ == '__main__':
    unittest.main()
