"""Incremental text index refresh and per-workspace build serialization."""

from contextlib import closing, contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

from . import context_knowledge as knowledge
from .context_paths import legacy_profile

INDEX_FORMAT = 1
CONFIG = 'context/workspace.json'
SOURCE_SUFFIXES = frozenset(
    'c cc cpp h hpp cs go java js jsx kt lua mjs php proto py rb rs sh sql swift ts tsx vue svelte'.split()
)
DOC_SUFFIXES = frozenset({'.md', '.mdx', '.rst', '.adoc'})
META_TABLE_SQL = (
    'CREATE TABLE meta_files('
    'path TEXT PRIMARY KEY, '
    'sha256 TEXT NOT NULL, '
    'bytes INTEGER NOT NULL, '
    'kind TEXT NOT NULL, '
    'doc_line TEXT, '
    'module_line TEXT)'
)
SYMBOL_PATTERN = re.compile(
    r'\s*(?:(?:local )?function\s+([\w.:]+)|def\s+([\w]+)|class\s+([\w]+)|struct\s+([\w]+))'
)


@contextmanager
def build_lock(root):
    """Acquire an exclusive advisory lock for root inside the temporary directory.

    Place lockfiles under tempfile.gettempdir() so root/context never contains
    transient lock artifacts. Keep the lockfile path stable across contenders.
    """
    resolved = str(Path(root).resolve())
    digest = hashlib.sha256(resolved.encode('utf-8')).hexdigest()[:16]
    lock_path = Path(tempfile.gettempdir()) / f'stratum-build-{digest}.lock'
    with lock_path.open('a+', encoding='utf-8') as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield lock_path
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def clean(s: str) -> str:
    """Collapse whitespace in text to single spaces for compact documentation summaries."""
    return re.sub(r'\s+', ' ', s).strip()


def classify_kind(rel: str, suffix: str, *, legacy: bool) -> str:
    """Classify a non-CVar workspace input as doc, source or notes for the active profile."""
    lower_suffix = suffix.lower()
    if legacy:
        is_doc = (
            rel.startswith('reference/ue4ss/docs/')
            or '/ue4ss/Docs/' in rel
            or (rel.startswith('reference/ue4ss/agent-guide/') and suffix == '.md')
        )
    else:
        is_doc = lower_suffix in DOC_SUFFIXES
    is_source = lower_suffix.lstrip('.') in SOURCE_SUFFIXES
    return 'doc' if is_doc else 'source' if is_source else 'notes'


def extract_file_index(
    rel: str,
    path: Path,
    raw: bytes,
    *,
    legacy: bool,
) -> tuple[str, str | None, str | None, list[tuple[str, str, str, int, str]]]:
    """Extract classification, sidecar summary lines and FTS5 chunks for one file."""
    text = raw.decode('utf-8-sig', errors='replace')
    lines = text.splitlines()
    kind = classify_kind(rel, path.suffix, legacy=legacy)
    heading = next((line.lstrip('# ').strip() for line in lines if line.startswith('#')), path.stem)
    doc_line = None
    if kind == 'doc':
        desc = next(
            (clean(line) for line in lines if line.strip() and not line.startswith(('#', '|', '```', '-', '>'))),
            '',
        )
        doc_line = f'{heading}\t{rel}\t{desc[:180]}'
    module_line = None
    if kind == 'source':
        symbols = []
        for number, line in enumerate(lines, 1):
            match = SYMBOL_PATTERN.match(line)
            if match:
                symbols.append(f'{next(value for value in match.groups() if value)}:{number}')
        module_line = f'{rel}\t' + ', '.join(symbols)
    chunks = []
    start = 0
    while start < len(lines):
        end = start
        size = 0
        while end < len(lines) and (size + len(lines[end]) < 1800 or end == start):
            if end > start + 3 and lines[end].startswith('##'):
                break
            size += len(lines[end]) + 1
            end += 1
        chunks.append((kind, heading, rel, start + 1, '\n'.join(lines[start:end])))
        start = end
    return kind, doc_line, module_line, chunks


def index_non_cvar_file(
    conn,
    rel: str,
    path: Path,
    raw: bytes,
    *,
    legacy: bool,
) -> tuple[str, str | None, str | None]:
    """Insert searchable chunks and meta_files metadata for one non-CVar input."""
    kind, doc_line, module_line, chunks = extract_file_index(rel, path, raw, legacy=legacy)
    if chunks:
        conn.executemany('INSERT INTO search VALUES(?,?,?,?,?)', chunks)
    conn.execute(
        'INSERT INTO meta_files(path, sha256, bytes, kind, doc_line, module_line) VALUES(?,?,?,?,?,?)',
        (rel, hashlib.sha256(raw).hexdigest(), len(raw), kind, doc_line, module_line),
    )
    return kind, doc_line, module_line


def _is_compatible(root: Path, *, legacy: bool) -> bool:
    """Verify whether the existing index, manifest, snapshot and sidecars support incremental refresh."""
    context_dir = root / 'context'
    db_path = context_dir / 'reference.sqlite3'
    manifest_path = context_dir / 'sources.json'
    if not db_path.is_file() or not manifest_path.is_file():
        return False
    try:
        raw_manifest = manifest_path.read_bytes()
        manifest = json.loads(raw_manifest.decode('utf-8'))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    if not isinstance(manifest, dict):
        return False
    expected_profile = 'unreal-engine' if legacy else 'engineering'
    if manifest.get('profile') != expected_profile:
        return False
    if type(manifest.get('index_format')) is not int or manifest.get('index_format') != INDEX_FORMAT:
        return False
    sidecars_meta = manifest.get('sidecars')
    if not isinstance(sidecars_meta, dict):
        return False
    expected_sidecars = {'docs-index.tsv', 'source-map.tsv'}
    if legacy:
        expected_sidecars.add('cvar-prefixes.tsv')
    if set(sidecars_meta) != expected_sidecars:
        return False
    for name, expected_sha in sidecars_meta.items():
        if not isinstance(name, str) or not isinstance(expected_sha, str):
            return False
        sidecar_path = context_dir / name
        if not sidecar_path.is_file():
            return False
        try:
            if knowledge.digest(sidecar_path.read_bytes()) != expected_sha:
                return False
        except OSError:
            return False
    required_tables = {'snapshot', 'meta_files', 'search'}
    if legacy:
        required_tables.add('cvars')
    try:
        db_uri = db_path.resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(db_uri, uri=True)) as conn:
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
            if not required_tables.issubset(tables):
                return False
            snap_rows = conn.execute('SELECT manifest_sha256 FROM snapshot').fetchall()
            if snap_rows != [(knowledge.digest(raw_manifest),)]:
                return False
            conn.execute('SELECT path, sha256, bytes, kind, doc_line, module_line FROM meta_files LIMIT 1').fetchall()
            conn.execute('SELECT count(*) FROM search').fetchone()
            if legacy:
                conn.execute('SELECT count(*) FROM cvars').fetchone()
    except (sqlite3.DatabaseError, OSError):
        return False
    return True


def build_changed(
    root,
    *,
    files_fn,
    require_inputs_fn,
    config_fn,
    full_build_fn,
    quiet: bool = False,
) -> str:
    """Incrementally refresh changed inputs in a staged copy, or fall back to full_build_fn.

    Check required inputs and six compatibility invariants before mutating a
    staged sibling SQLite copy. Rebuild the knowledge catalog, deterministic TSV
    sidecars and sources.json, then atomically replace published artifacts.
    """
    root = Path(root)
    require_inputs_fn(root)
    legacy = legacy_profile()
    if not _is_compatible(root, legacy=legacy):
        return full_build_fn(root, quiet=quiet)

    if legacy:
        from .context_unreal_engine import CVAR_CACHE, cvar_prefixes, index_cvars
        cvar_cache_rel = CVAR_CACHE
    else:
        cvar_cache_rel = None

    config = None if legacy else config_fn(root)
    new_files = dict(files_fn(root, legacy, config))
    new_info = {}
    for rel in sorted(new_files):
        path = new_files[rel]
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        kind = 'cvar' if (legacy and rel == cvar_cache_rel) else classify_kind(rel, path.suffix, legacy=legacy)
        new_info[rel] = (path, raw, sha, len(raw), kind)

    context_dir = root / 'context'
    db_path = context_dir / 'reference.sqlite3'
    with tempfile.NamedTemporaryFile(
        dir=context_dir, prefix='.reference-', suffix='.sqlite3', delete=False
    ) as staged_db:
        temp = Path(staged_db.name)

    try:
        shutil.copyfile(db_path, temp)
        with tempfile.TemporaryDirectory(dir=context_dir, prefix='.context-build-') as directory:
            staging = Path(directory)
            with closing(sqlite3.connect(temp)) as conn:
                old_meta = {
                    path: (sha, size, kind, doc_line, module_line)
                    for path, sha, size, kind, doc_line, module_line in conn.execute(
                        'SELECT path, sha256, bytes, kind, doc_line, module_line FROM meta_files'
                    )
                }
                deleted = sorted(path for path in old_meta if path not in new_info)
                modified = sorted(
                    path
                    for path in new_info
                    if path in old_meta
                    and old_meta[path][:3] != (new_info[path][2], new_info[path][3], new_info[path][4])
                )
                added = sorted(path for path in new_info if path not in old_meta)

                for rel in (*deleted, *modified):
                    if (legacy and rel == cvar_cache_rel) or old_meta[rel][2] == 'cvar':
                        conn.execute('DELETE FROM cvars')
                        conn.execute("DELETE FROM search WHERE kind = 'cvar'")
                    else:
                        conn.execute('DELETE FROM search WHERE path = ?', (rel,))
                    conn.execute('DELETE FROM meta_files WHERE path = ?', (rel,))

                for rel in sorted((*added, *modified)):
                    path, raw, sha, size, _ = new_info[rel]
                    if legacy and rel == cvar_cache_rel:
                        lines = raw.decode('utf-8-sig', errors='replace').splitlines()
                        index_cvars(conn, lines)
                        conn.execute(
                            'INSERT INTO meta_files(path, sha256, bytes, kind, doc_line, module_line) '
                            'VALUES(?,?,?,?,?,?)',
                            (rel, sha, size, 'cvar', None, None),
                        )
                    else:
                        index_non_cvar_file(conn, rel, path, raw, legacy=legacy)

                docs = [
                    row[0]
                    for row in conn.execute(
                        'SELECT doc_line FROM meta_files WHERE doc_line IS NOT NULL ORDER BY path'
                    )
                ]
                modules = [
                    row[0]
                    for row in conn.execute(
                        'SELECT module_line FROM meta_files WHERE module_line IS NOT NULL ORDER BY path'
                    )
                ]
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

                indexed = conn.execute('SELECT count(*) FROM search').fetchone()[0]
                entries = {
                    rel: {'path': rel, 'bytes': new_info[rel][3], 'sha256': new_info[rel][2]}
                    for rel in sorted(new_info)
                }
                if not legacy and config is not None:
                    entries[CONFIG] = {
                        'path': CONFIG,
                        'bytes': len(config),
                        'sha256': knowledge.digest(config),
                        'role': 'configuration',
                    }
                conn.execute('DROP TABLE IF EXISTS knowledge')
                for path, entry in knowledge.build_catalog(root, conn, entries).items():
                    if path in entries and entries[path]['sha256'] != entry['sha256']:
                        raise ValueError(f'Source changed during build: {path}')
                    entries[path] = entry
                manifest = [entries[path] for path in sorted(entries)]
                cvcount = conn.execute('SELECT count(*) FROM cvars').fetchone()[0] if legacy else 0
                metadata = {
                    'profile': 'unreal-engine' if legacy else 'engineering',
                    'index_format': INDEX_FORMAT,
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
                conn.execute('DELETE FROM snapshot')
                conn.execute('INSERT INTO snapshot VALUES (?)', (knowledge.digest(marker),))
                conn.commit()

            temp.replace(db_path)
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
