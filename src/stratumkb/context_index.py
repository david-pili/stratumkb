#!/usr/bin/env python3
"""Build and query a local source-linked engineering knowledge base."""
import argparse, hashlib, json, re, sqlite3, sys, tempfile
import os
from contextlib import closing, nullcontext
from pathlib import Path, PurePosixPath

from . import context_incremental as incremental
from . import context_knowledge as knowledge
from . import context_features as features
from . import context_search as search_mod
from .context_paths import is_external_path, legacy_profile, workspace_path

CONFIG = 'context/workspace.json'
SOURCE_SUFFIXES = incremental.SOURCE_SUFFIXES
DOC_SUFFIXES = incremental.DOC_SUFFIXES
ENGINEERING_SUFFIXES = (knowledge.TEXT_SUFFIXES | DOC_SUFFIXES
                        | {'.' + suffix for suffix in SOURCE_SUFFIXES | {'toml', 'yaml', 'yml'}}) - {'.log'}
SKIP_DIRECTORIES = {'node_modules', '__pycache__'}
GENERATED_INPUTS = {CONFIG, features.POLICY, *(f'context/{name}' for name in (
    'reference.sqlite3', 'sources.json', 'docs-index.tsv', 'source-map.tsv', 'cvar-prefixes.tsv',
))}
SETUP = 'Run stratum demo DEST for a demo, or see README.md for local inputs.'


def require_text_inputs(root):
    """Require taxonomy when records or the legacy profile need it, plus the legacy cache.

    Raise ValueError with setup guidance for missing inputs. Engineering text-only
    workspaces require neither a taxonomy nor any optional domain resources.
    """
    if legacy_profile():
        from .context_unreal_engine import CVAR_CACHE
        needed = (knowledge.TAXONOMY, CVAR_CACHE)
    else:
        needed = (knowledge.TAXONOMY,) if knowledge.inputs(root) else ()
    missing = [path for path in needed if not (root / path).is_file()]
    if missing:
        raise ValueError(f'Missing text index inputs: {", ".join(missing)}. {SETUP}')


def clean(s):
    """Collapse whitespace in text to single spaces for compact documentation summaries."""
    return re.sub(r'\s+', ' ', s).strip()


def engineering_config(root):
    """Return raw workspace configuration bytes, or None when no config file exists."""
    try:
        return workspace_path(root, CONFIG).read_bytes()
    except FileNotFoundError:
        return None


def engineering_files(root, config):
    """Return logical-path to Path mappings for configured engineering text inputs.

    Parse config bytes as exactly an index_paths list, or default to local docs/.
    Resolve paths through workspace containment rules. Directory discovery filters
    suffixes and skips hidden/generated entries and dependency/cache directories;
    explicit files are deliberately accepted without suffix filtering. Raise
    ValueError for invalid, missing, hidden or generated configured roots.
    """
    if config is None:
        roots = ['docs'] if (root / 'docs').is_dir() else []
    else:
        data = json.loads(config)
        if (not isinstance(data, dict) or set(data) != {'index_paths'}
                or not isinstance(data['index_paths'], list)
                or any(not isinstance(path, str) for path in data['index_paths'])):
            raise ValueError(f'{CONFIG} must contain an index_paths list of workspace-relative paths.')
        roots = data['index_paths']
    found = {}
    for logical in roots:
        base = workspace_path(root, logical)
        parts = PurePosixPath(logical).parts
        if logical in GENERATED_INPUTS or any(part.startswith('.') or part in SKIP_DIRECTORIES for part in parts):
            raise ValueError(f'Hidden or generated index path: {logical}')
        if base.is_file():
            found[logical] = base
            continue
        if not base.is_dir():
            raise ValueError(f'Configured index path is missing: {logical}')
        if base.is_symlink():
            raise ValueError(f'Index directories must be real paths: {logical}')
        for directory, dirs, names in os.walk(base):
            parent = Path(directory)
            dirs[:] = [name for name in dirs if not name.startswith('.') and name not in SKIP_DIRECTORIES]
            for name in names:
                path = parent / name
                if (name.startswith('.') or path.suffix.lower() not in ENGINEERING_SUFFIXES
                        or not path.is_file()):
                    continue
                key = (PurePosixPath(logical) / path.relative_to(base).as_posix()).as_posix()
                if key not in GENERATED_INPUTS:
                    found[key] = workspace_path(root, key)
    return found


def files(root, legacy, config):
    """Return sorted logical-path/Path pairs from the active engineering or legacy discovery route."""
    if legacy:
        from .context_unreal_engine import files as domain_files
        return sorted(domain_files(root).items())
    return sorted(engineering_files(root, config).items())


def connect(root):
    """Open the current text index read-only, or raise ValueError if it is missing.

    The caller must close the SQLite connection. Opening alone does not establish
    manifest coupling or source freshness.
    """
    if not (root / 'context/reference.sqlite3').exists():
        raise ValueError(f'Missing text index. Run stratum build in a configured workspace. {SETUP}')
    return sqlite3.connect((root / 'context/reference.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)
def _build_full(root, quiet=False):
    """Stage and publish the text index, catalog, manifest and navigation sidecars without locking."""
    root = Path(root)
    require_text_inputs(root)
    (root / 'context').mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=(root / 'context'), prefix='.reference-', suffix='.sqlite3', delete=False) as staged_db:
        temp = Path(staged_db.name)
    try:
        with tempfile.TemporaryDirectory(dir=(root / 'context'), prefix='.context-build-') as directory:
            staging = Path(directory)
            with closing(sqlite3.connect(temp)) as c:
                message, sidecars = stage_index(root, c, staging)
            # The manifest commits the generation after its database and sidecars.
            temp.replace((root / 'context/reference.sqlite3'))
            for name in (*sidecars, 'sources.json'):
                (staging / name).replace((root / 'context') / name)
            if 'cvar-prefixes.tsv' not in sidecars:
                ((root / 'context') / 'cvar-prefixes.tsv').unlink(missing_ok=True)
    finally:
        temp.unlink(missing_ok=True)
    if not quiet:
        print(message)
    return message


def build(root, *, changed=False, quiet=False):
    """Stage and publish the text index, catalog, manifest and navigation sidecars.

    Acquire the per-workspace build lock once and run either a full build or an
    incremental refresh (falling back to a full build when existing artifacts are
    missing or incompatible). Print summary counts unless quiet is True, and
    return the summary message.
    """
    root = Path(root)
    with incremental.build_lock(root):
        if changed:
            return incremental.build_changed(
                root,
                files_fn=files,
                require_inputs_fn=require_text_inputs,
                config_fn=engineering_config,
                full_build_fn=_build_full,
                quiet=quiet,
            )
        return _build_full(root, quiet=quiet)


def stage_index(root, c, staging):
    """Populate a staging SQLite connection and sidecar directory from originals.

    Extract contiguous searchable chunks and heuristic symbols via
    context_incremental, record meta_files entries, validate authored records,
    and fingerprint inputs/configuration/sidecars in a coupled manifest.
    Commit the connection and return (summary, sidecar names). Profile-specific
    CVar indexing is optional; no runtime execution or behavior is inferred.
    """
    legacy = legacy_profile()
    if legacy:
        from .context_unreal_engine import CVAR_CACHE, create_cvar_table, index_cvars, cvar_prefixes
        create_cvar_table(c)
    else:
        CVAR_CACHE = None
    c.execute('CREATE VIRTUAL TABLE search USING fts5(kind UNINDEXED,title,path UNINDEXED,line UNINDEXED,body, tokenize="unicode61")')
    c.execute(incremental.META_TABLE_SQL)
    manifest=[]; docs=[]; modules=[]; cvcount=0
    config = None if legacy else engineering_config(root)
    for rel, p in files(root, legacy, config):
        raw=p.read_bytes()
        sha=hashlib.sha256(raw).hexdigest()
        manifest.append({'path':rel,'bytes':len(raw),'sha256':sha})
        if legacy and rel == CVAR_CACHE:
            lines=raw.decode('utf-8-sig',errors='replace').splitlines()
            cvcount = index_cvars(c, lines)
            c.execute(
                'INSERT INTO meta_files(path, sha256, bytes, kind, doc_line, module_line) '
                'VALUES(?,?,?,?,?,?)',
                (rel, sha, len(raw), 'cvar', None, None),
            )
            continue
        _, doc_line, module_line = incremental.index_non_cvar_file(c, rel, p, raw, legacy=legacy)
        if doc_line is not None:
            docs.append(doc_line)
        if module_line is not None:
            modules.append(module_line)
    indexed=c.execute('SELECT count(*) FROM search').fetchone()[0]
    entries = {entry['path']: entry for entry in manifest}
    if config is not None:
        entries[CONFIG] = {'path': CONFIG, 'bytes': len(config), 'sha256': knowledge.digest(config),
                           'role': 'configuration'}
    for path, entry in knowledge.build_catalog(root, c, entries).items():
        if path in entries and entries[path]['sha256'] != entry['sha256']:
            raise ValueError(f'Source changed during build: {path}')
        entries[path] = entry
    manifest = [entries[path] for path in sorted(entries)]
    sidecars = {
        'docs-index.tsv': 'Title\tSource\tIntroduction excerpt (not a complete contract)\n' + '\n'.join(docs) + '\n',
        'source-map.tsv': 'Source\tDeclared symbols and line numbers (heuristic)\n' + '\n'.join(modules) + '\n',
    }
    if legacy:
        sidecars['cvar-prefixes.tsv'] = cvar_prefixes(c)
    for name, content in sidecars.items():
        (staging / name).write_bytes(content.encode('utf-8'))
    metadata = {
        'profile': 'unreal-engine' if legacy else 'engineering',
        'index_format': incremental.INDEX_FORMAT,
        'inputs': manifest,
        **({'cvars': cvcount} if legacy else {}),
        'search_chunks': indexed,
        'sidecars': {name: knowledge.digest(content.encode('utf-8')) for name, content in sidecars.items()},
    }
    marker = (json.dumps(metadata, indent=2) + '\n').encode('utf-8')
    (staging / 'sources.json').write_bytes(marker)
    c.execute('CREATE TABLE snapshot(manifest_sha256 TEXT NOT NULL)')
    c.execute('INSERT INTO snapshot VALUES (?)', (knowledge.digest(marker),))
    c.commit()
    cvar_summary = f'{cvcount} CVars, ' if legacy else ''
    return f'Indexed {len(manifest)} files, {cvar_summary}{len(docs)} docs, {indexed} searchable chunks.', sidecars

def check(root):
    """Check text generation coupling, sidecars, input membership and original hashes.

    Print Fresh or changed paths and return False/True for fresh/stale inputs.
    Raise ValueError for missing or mismatched generation/profile/sidecars.
    This does not regenerate inputs or validate a derived function reference
    against its source; that reference requires its separate generator check.
    """
    require_text_inputs(root)
    if not ((root / 'context') / 'sources.json').is_file():
        raise ValueError('Missing text index manifest. Run stratum build.')
    raw = ((root / 'context') / 'sources.json').read_bytes()
    manifest = json.loads(raw)
    if manifest.get('profile', 'stalker2') != ('unreal-engine' if legacy_profile() else 'engineering'):
        raise ValueError('STALE: workspace profile changed. Rebuild the context index.')
    with closing(connect(root)) as c:
        exists = c.execute("SELECT 1 FROM sqlite_master WHERE name = 'snapshot'").fetchone()
        if not exists or c.execute('SELECT manifest_sha256 FROM snapshot').fetchone() != (knowledge.digest(raw),):
            raise ValueError('STALE: database/manifest generation mismatch. Rebuild the context index.')
    for name, sha in manifest['sidecars'].items():
        path = (root / 'context') / name
        if not path.is_file() or knowledge.digest(path.read_bytes()) != sha:
            raise ValueError(f'STALE: sidecar/manifest mismatch ({name}). Rebuild the context index.')

    entries = manifest['inputs']
    old = {e['path']: e['sha256'] for e in entries}
    legacy = legacy_profile()
    config = None if legacy else engineering_config(root)
    paths = {rel for rel, _ in files(root, legacy, config)}
    if config is not None:
        paths.add(CONFIG)
    paths.update(p.relative_to(root).as_posix() for p in knowledge.inputs(root))
    paths.update(entry['path'] for entry in entries if entry.get('role') == 'citation')
    current = {}
    for rel in paths:
        try:
            current[rel] = knowledge.digest(knowledge.workspace_path(root, rel).read_bytes())
        except (OSError, ValueError):
            continue
    changed = sorted(k for k in old.keys() | current.keys() if old.get(k) != current.get(k))
    print('STALE: ' + ', '.join(changed) if changed else f'Fresh: {len(entries)} source hashes verified.')
    return bool(changed)


def indexed_external_sources(root, connection):
    """Return external input hashes after checking database/manifest generation coupling.

    Raise ValueError on a mismatched generation. These recorded hashes still need
    comparison with original bytes before returning trusted external excerpts.
    """
    raw = ((root / 'context') / 'sources.json').read_bytes()
    if connection.execute('SELECT manifest_sha256 FROM snapshot').fetchone() != (knowledge.digest(raw),):
        raise ValueError('Index generation mismatch. Run build and check before using source routes.')
    return {entry['path']: entry['sha256'] for entry in json.loads(raw)['inputs']
            if is_external_path(entry['path'])}

def packet_budget(value):
    """Parse a bounded UTF-8 byte budget or raise argparse.ArgumentTypeError."""
    try:
        budget = int(value)
    except ValueError:
        budget = 0
    if not knowledge.MIN_PACKET <= budget <= knowledge.MAX_PACKET:
        raise argparse.ArgumentTypeError(f'budget must be {knowledge.MIN_PACKET}..{knowledge.MAX_PACKET} UTF-8 bytes')
    return budget


def max_bytes_limit(value):
    """Parse a UTF-8 byte cap >= MIN_PACKET for ordinary show output, or raise ArgumentTypeError."""
    try:
        limit = int(value)
    except ValueError:
        limit = 0
    if limit < knowledge.MIN_PACKET:
        raise argparse.ArgumentTypeError(f'max-bytes must be at least {knowledge.MIN_PACKET} UTF-8 bytes')
    return limit


def context_lines_count(value):
    """Parse a bounded --context-lines count (0..50) or raise argparse.ArgumentTypeError."""
    try:
        count = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError('context-lines must be 0..50') from None
    if not 0 <= count <= 50:
        raise argparse.ArgumentTypeError('context-lines must be 0..50')
    return count



def main(root, argv=None):
    """Parse and dispatch generic index/retrieval commands and optional domain commands.

    Build/check mutate or verify projections; search/read and catalog commands
    print bounded results. External indexed excerpts are checked against originals.
    CLI constraints and missing resources fail rather than imply domain coverage.
    """
    ap=argparse.ArgumentParser(description=__doc__); sp=ap.add_subparsers(dest='cmd',required=True)
    q=sp.add_parser('build')
    q.add_argument('--changed', action='store_true',
                   help='incrementally re-index only added, modified, or deleted inputs when compatible')
    q=sp.add_parser('check')
    q.add_argument('--exit-zero-on-stale', '--warn-only', action='store_true', dest='exit_zero_on_stale',
                   help='exit 0 when the index is stale; still fail on missing index or config errors')
    q=sp.add_parser('features'); q.add_argument('--json', action='store_true')
    kinds = ['doc', 'source', 'notes']
    if legacy_profile():
        from .context_unreal_engine import add_commands
        add_commands(sp)
        kinds.append('cvar')
    q=sp.add_parser('search'); q.add_argument('query'); q.add_argument('--kind',choices=kinds); q.add_argument('--limit',type=int,default=5); q.add_argument('--chars',type=int,default=850)
    q.add_argument('--path', dest='path_prefix', metavar='PREFIX',
                   help='filter results to logical paths starting with PREFIX')
    search_modes = q.add_mutually_exclusive_group()
    search_modes.add_argument('--files-only', action='store_true',
                              help='emit deduplicated matching paths one per line')
    search_modes.add_argument('--compact', action='store_true',
                              help='emit single-line summaries with resolved line numbers')
    search_modes.add_argument('--context-lines', type=context_lines_count, metavar='N',
                              help='show N surrounding lines (0..50) around each matched line')
    q.add_argument('--refresh', action='store_true',
                   help='incrementally refresh the index before searching')
    q=sp.add_parser('read'); q.add_argument('path'); q.add_argument('--line',type=int,default=1); q.add_argument('--lines',type=int,default=45)
    q=sp.add_parser('goal'); q.add_argument('query'); q.add_argument('--limit',type=int,choices=range(1,6),default=3)
    q=sp.add_parser('show'); q.add_argument('id'); q.add_argument('--target-build')
    selectors = q.add_mutually_exclusive_group()
    selectors.add_argument('--sources', action='store_true', help='expand direct pinned evidence references')
    selectors.add_argument('--source', type=int, metavar='N',
                           help='expand reference N (1-based reference index)')
    selectors.add_argument('--full', action='store_true',
                           help='disable the 2,500-byte truncation on ordinary show output')
    selectors.add_argument('--max-bytes', type=max_bytes_limit, metavar='BYTES',
                           help='ordinary show output limit in UTF-8 bytes (minimum 256)')
    q.add_argument('--budget', type=packet_budget, metavar='BYTES',
                   help='expansion output budget in UTF-8 bytes (256–16384; default: 2500)')
    q=sp.add_parser('history'); q.add_argument('query'); q.add_argument('--target-build')
    q.add_argument('--limit',type=int,choices=range(1,6),default=3)
    q=sp.add_parser('context'); q.add_argument('query'); q.add_argument('--target-build')
    q.add_argument('--budget',type=packet_budget,default=knowledge.OUTPUT_LIMIT)
    q.add_argument('--exclude',action='extend',nargs='+',default=[],metavar='ID')
    a=ap.parse_args(argv)
    if a.cmd == 'search' and a.path_prefix is not None and not a.path_prefix:
        ap.error('--path must not be empty')
    if a.cmd == 'show':
        expanding = a.sources or a.source is not None
        if a.budget is not None and not expanding:
            ap.error('--budget requires --sources or --source')
        if expanding:
            if knowledge.record_type(a.id) != 'evidence':
                ap.error('source expansion requires an evidence ID')
            for feature in ('exact_lookup', 'research_history', 'original_reads'):
                features.require(root, feature)
        a.budget = knowledge.OUTPUT_LIMIT if a.budget is None else a.budget
    if a.cmd == 'features':
        report = features.inspect(root)
        print(json.dumps(report, indent=2) if a.json else '\n'.join(
            f'{key}: declared={report["declared"][key]} effective={value} available={report["available"][key]}'
            for key, value in report['effective'].items()))
        return
    gate = {'search': 'lexical_search', 'read': 'original_reads', 'show': 'exact_lookup',
            'history': 'research_history', 'context': 'context_packets',
            'cvar': 'cvar_lookup', 'subsystem': 'subsystem_discovery',
            'metadata-code': 'code_links', 'metadata-search': 'metadata_retrieval',
            'metadata-detail': 'metadata_retrieval', 'metadata-resolve': 'metadata_retrieval'}
    if a.cmd in gate:
        features.require(root, gate[a.cmd])
    if a.cmd == 'show' and knowledge.record_type(a.id) in knowledge.HISTORY_TYPES:
        features.require(root, 'research_history')
    if a.cmd == 'goal' and not any(features.enabled(root, key) for key in
                                  ('exact_lookup', 'objective_matching', 'objective_routes')):
        raise ValueError('Feature disabled: goal retrieval (context/features.json).')
    if a.cmd.startswith('metadata-'):
        from . import context_metadata as metadata
        if a.cmd == 'metadata-build' or not (root / 'context/metadata-current.json').is_file():
            if not (root / metadata.MANIFEST).is_file():
                raise ValueError(f'Missing metadata inputs: {metadata.MANIFEST}. '
                                 'See examples/unreal-engine.md for attaching a local corpus.')
        if a.cmd in ('metadata-build', 'metadata-check'):
            marker = metadata.build(root) if a.cmd == 'metadata-build' else metadata.check(root)
            print(f'Metadata {a.cmd[9:]} verified: {sum(marker["counts"].values())} original records; {marker["logical_sha256"]}')
        else:
            result = (metadata.search(root, a.query, a.capture, a.lane, a.kind, a.class_name) if a.cmd == 'metadata-search'
                      else metadata.code_links(root, a.id, a.capture) if a.cmd == 'metadata-code'
                      else metadata.detail(root, a.id, a.capture, a.offset, a.cmd == 'metadata-resolve'))
            sys.stdout.buffer.write(result.encode('utf-8'))
        return
    if a.cmd=='build': build(root, changed=a.changed); return
    if a.cmd=='check':
        try:
            stale = check(root)
        except ValueError as error:
            if a.exit_zero_on_stale and str(error).startswith('STALE:'):
                print(error)
                return
            raise
        raise SystemExit(0 if a.exit_zero_on_stale else stale)
    if a.cmd=='read':
        if a.line<1 or not 1<=a.lines<=200: raise SystemExit('Use positive line and 1..200 lines')
        p = workspace_path(root, a.path)
        result = knowledge.read_text(p, knowledge.READ_LIMIT)
        if result is None or not result[1]:
            raise ValueError('Source exceeds the read budget or changed during the read.')
        raw = result[0]
        if is_external_path(a.path) and (root / 'context/reference.sqlite3').is_file():
            with closing(connect(root)) as connection:
                expected = indexed_external_sources(root, connection).get(a.path)
            if expected is not None and knowledge.digest(raw) != expected:
                raise ValueError(f'Source changed [{a.path}]. {knowledge.REBUILD}')
        for n,l in enumerate(raw.decode('utf-8', errors='replace').splitlines(),1):
            if a.line<=n<a.line+a.lines: print(f'{n}: {l}')
        return
    if a.cmd == 'search':
        if not 1 <= a.limit <= 30 or not 80 <= a.chars <= 6000:
            raise SystemExit('limit must be 1..30; chars 80..6000')
        if a.refresh:
            build(root, changed=True, quiet=True)
    needs_index = not (a.cmd == 'context' and not any(
        features.enabled(root, key) for key in ('exact_lookup', 'objective_matching', 'research_history',
                                               'cvar_lookup')))
    with closing(connect(root)) if needs_index else nullcontext(None) as c:
        if a.cmd == 'subsystem':
            from .context_subsystem import discover

            print(discover(root, c, a.query, a.group, a.role, a.limit, a.offset))
        elif a.cmd in ('goal', 'show', 'history', 'context'):
            target = a.id if a.cmd == 'show' else a.query
            show_max_bytes = None if getattr(a, 'full', False) else (
                a.max_bytes if getattr(a, 'max_bytes', None) is not None else knowledge.OUTPUT_LIMIT
            )
            report = knowledge.query(root, c, a.cmd, target, getattr(a, 'limit', 3),
                                     budget=getattr(a, 'budget', knowledge.OUTPUT_LIMIT),
                                     exclude=[key.casefold() for key in getattr(a, 'exclude', []) if key],
                                     target_build=getattr(a, 'target_build', None),
                                     sources=getattr(a, 'sources', False), source=getattr(a, 'source', None),
                                     max_bytes=show_max_bytes)
            sys.stdout.buffer.write((report + '\n').encode('utf-8'))
        elif a.cmd=='cvar':
            row=c.execute('SELECT * FROM cvars WHERE name=? COLLATE NOCASE',(a.name,)).fetchone()
            if not row: raise SystemExit('No exact match in supplied cache. Try search.')
            name,origin,value,help_,path,line=row
            print(f'{name} = {value}\nCache origin marker: {origin}; snapshot, not a live reading or access flag.\n{path}:{line}\n{help_}')
        else:
            lines, matched = search_mod.run_search(
                root,
                c,
                a.query,
                kind=a.kind,
                limit=a.limit,
                chars=a.chars,
                path_prefix=a.path_prefix,
                files_only=a.files_only,
                compact=a.compact,
                context_lines=a.context_lines,
                cvar_enabled=features.enabled(root, 'cvar_lookup'),
                history_enabled=features.enabled(root, 'research_history'),
            )
            for line in lines:
                print(line)
            if not matched:
                print('No matches. Try fewer terms, a function name, or rg on context/*-index.tsv.')
