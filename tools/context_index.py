#!/usr/bin/env python3
"""Build and query a local, source-linked modding reference. Standard library only."""
import argparse, collections, hashlib, json, re, sqlite3, sys, tempfile
from contextlib import closing
from pathlib import Path

import context_knowledge as knowledge
import context_subsystem as subsystem
from context_paths import is_mod_path, mod_root, workspace_path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'context'
DB = OUT / 'reference.sqlite3'
TEXT_INPUTS = ('reference/cvars/cvar-cache.tsv', knowledge.TAXONOMY)
SETUP = 'Run python3 tools/context_demo.py DEST for a demo, or see README.md for local inputs.'


def require_text_inputs():
    missing = [path for path in TEXT_INPUTS if not (ROOT / path).is_file()]
    if missing:
        raise ValueError(f'Missing text index inputs: {", ".join(missing)}. {SETUP}')


def clean(s):
    return re.sub(r'\s+', ' ', s).strip()
def unescape(s):
    return re.sub(r'\\([trn\\])', lambda m: {'t':'\t','r':'\r','n':'\n','\\':'\\'}[m[1]], s)
def files():
    mods = mod_root(ROOT)
    found = {}
    for folder in ['reference/ue4ss/docs', 'projects/FSRControlPanel', 'profiles/graphics', 'benchmarks/reports', 'reference/ue4ss/distributions/dev-4.0.0', 'reference/ue4ss/dev-runtime.md', 'reference/ue4ss/agent-guide']:
        owner = mods if is_mod_path(folder) else ROOT
        base = workspace_path(ROOT, folder)
        for p in ([base] if base.is_file() else base.rglob('*')):
            relative = p.relative_to(owner)
            if not p.is_file() or 'archives' in relative.parts or p.suffix.lower() not in knowledge.TEXT_SUFFIXES - {'.log', '.tsv'}:
                continue
            path = workspace_path(ROOT, relative.as_posix())
            if 'Docs' in relative.parts:
                canonical = workspace_path(ROOT, 'reference/ue4ss/docs/' +
                                           Path(*relative.parts[relative.parts.index('Docs') + 1:]).as_posix())
                if canonical.is_file() and canonical.read_bytes() == p.read_bytes():
                    continue  # Index duplicates once; include future changed/new bundled docs.
            found[relative.as_posix()] = path
    cache = TEXT_INPUTS[0]
    found[cache] = workspace_path(ROOT, cache)
    return sorted(found.items())
def connect():
    if not DB.exists():
        raise ValueError(f'Missing text index. Run python3 tools/context_index.py build in a configured workspace. {SETUP}')
    return sqlite3.connect(DB.resolve().as_uri() + '?mode=ro', uri=True)
def build():
    require_text_inputs()
    mod_root(ROOT)
    OUT.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=OUT, prefix='.reference-', suffix='.sqlite3', delete=False) as staged_db:
        temp = Path(staged_db.name)
    try:
        with tempfile.TemporaryDirectory(dir=OUT, prefix='.context-build-') as directory:
            staging = Path(directory)
            with closing(sqlite3.connect(temp)) as c:
                message, sidecars = stage_index(c, staging)
            # The manifest commits the generation after its database and sidecars.
            temp.replace(DB)
            for name in (*sidecars, 'sources.json'):
                (staging / name).replace(OUT / name)
    finally:
        temp.unlink(missing_ok=True)
    print(message)

def stage_index(c, staging):
    c.executescript('CREATE TABLE cvars(name TEXT PRIMARY KEY, origin TEXT, value TEXT, help TEXT, path TEXT, line INTEGER); CREATE VIRTUAL TABLE search USING fts5(kind UNINDEXED,title,path UNINDEXED,line UNINDEXED,body, tokenize="unicode61");')
    manifest=[]; docs=[]; modules=[]; counts=collections.Counter(); cvcount=0
    for rel, p in files():
        raw=p.read_bytes(); text=raw.decode('utf-8-sig',errors='replace'); lines=text.splitlines()
        manifest.append({'path':rel,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        if p.suffix=='.tsv':
            for n,l in enumerate(lines,1):
                if not l or l.startswith('#'): continue
                cells=l.split('\t',3)
                if len(cells)!=4: raise ValueError(f'Malformed cache row {n}')
                name,origin,value,help_=map(unescape,cells)
                c.execute('INSERT INTO cvars VALUES(?,?,?,?,?,?)',(name,origin,value,help_,rel,n))
                c.execute('INSERT INTO search VALUES(?,?,?,?,?)',('cvar',name,rel,n,help_))
                counts[name.split('.')[0]]+=1; cvcount+=1
            continue
        kind='doc' if (rel.startswith('reference/ue4ss/docs/') or '/ue4ss/Docs/' in rel or (rel.startswith('reference/ue4ss/agent-guide/') and p.suffix == '.md')) else 'source' if p.suffix in {'.lua','.c','.py','.js','.sh'} else 'notes'
        heading=next((l.lstrip('# ').strip() for l in lines if l.startswith('#')),p.stem)
        if kind=='doc':
            desc=next((clean(l) for l in lines if l.strip() and not l.startswith(('#','|','```','-','>'))),'')
            docs.append(f'{heading}\t{rel}\t{desc[:180]}')
        if kind=='source':
            symbols=[]
            for n,l in enumerate(lines,1):
                m=re.match(r'\s*(?:(?:local )?function\s+([\w.:]+)|def\s+([\w]+)|class\s+([\w]+))',l)
                if m: symbols.append(f'{next(v for v in m.groups() if v)}:{n}')
            modules.append(f'{rel}\t'+', '.join(symbols))
        # Exact contiguous source chunks. No prose/code rewritten or discarded.
        start=0
        while start<len(lines):
            end=start; size=0
            while end<len(lines) and (size+len(lines[end])<1800 or end==start):
                if end>start+3 and lines[end].startswith('##'): break
                size+=len(lines[end])+1; end+=1
            c.execute('INSERT INTO search VALUES(?,?,?,?,?)',(kind,heading,rel,start+1,'\n'.join(lines[start:end])))
            start=end
    assert c.execute('SELECT count(*) FROM cvars').fetchone()[0]==cvcount
    indexed=c.execute('SELECT count(*) FROM search').fetchone()[0]
    entries = {entry['path']: entry for entry in manifest}
    for path, entry in knowledge.build_catalog(ROOT, c, entries).items():
        if path in entries and entries[path]['sha256'] != entry['sha256']:
            raise ValueError(f'Source changed during build: {path}')
        entries[path] = entry
    manifest = [entries[path] for path in sorted(entries)]
    sidecars = {
        'docs-index.tsv': 'Title\tSource\tIntroduction excerpt (not a complete contract)\n' + '\n'.join(docs) + '\n',
        'source-map.tsv': 'Source\tDeclared symbols and line numbers (heuristic)\n' + '\n'.join(modules) + '\n',
        'cvar-prefixes.tsv': 'Prefix\tCount\n' + ''.join(f'{k}\t{v}\n' for k, v in counts.most_common()),
    }
    for name, content in sidecars.items():
        (staging / name).write_bytes(content.encode('utf-8'))
    metadata = {
        'inputs': manifest, 'cvars': cvcount, 'search_chunks': indexed,
        'sidecars': {name: knowledge.digest(content.encode('utf-8')) for name, content in sidecars.items()},
    }
    marker = (json.dumps(metadata, indent=2) + '\n').encode('utf-8')
    (staging / 'sources.json').write_bytes(marker)
    c.execute('CREATE TABLE snapshot(manifest_sha256 TEXT NOT NULL)')
    c.execute('INSERT INTO snapshot VALUES (?)', (knowledge.digest(marker),))
    c.commit()
    return f'Indexed {len(manifest)} files, {cvcount} CVars, {len(docs)} docs, {indexed} searchable chunks.', sidecars

def check():
    require_text_inputs()
    mod_root(ROOT)
    if not (OUT / 'sources.json').is_file():
        raise ValueError('Missing text index manifest. Run python3 tools/context_index.py build.')
    raw = (OUT / 'sources.json').read_bytes()
    manifest = json.loads(raw)
    with closing(connect()) as c:
        exists = c.execute("SELECT 1 FROM sqlite_master WHERE name = 'snapshot'").fetchone()
        if not exists or c.execute('SELECT manifest_sha256 FROM snapshot').fetchone() != (knowledge.digest(raw),):
            raise ValueError('STALE: database/manifest generation mismatch. Rebuild the context index.')
    for name, sha in manifest['sidecars'].items():
        path = OUT / name
        if not path.is_file() or knowledge.digest(path.read_bytes()) != sha:
            raise ValueError(f'STALE: sidecar/manifest mismatch ({name}). Rebuild the context index.')

    entries = manifest['inputs']
    old = {e['path']: e['sha256'] for e in entries}
    paths = {rel for rel, _ in files()}
    paths.update(p.relative_to(ROOT).as_posix() for p in knowledge.inputs(ROOT))
    paths.update(entry['path'] for entry in entries if entry.get('role') == 'citation')
    current = {}
    for rel in paths:
        try:
            current[rel] = knowledge.digest(knowledge.workspace_path(ROOT, rel).read_bytes())
        except (OSError, ValueError):
            continue
    changed = sorted(k for k in old.keys() | current.keys() if old.get(k) != current.get(k))
    print('STALE: ' + ', '.join(changed) if changed else f'Fresh: {len(entries)} source hashes verified.')
    return bool(changed)


def indexed_mod_sources(connection):
    raw = (OUT / 'sources.json').read_bytes()
    if connection.execute('SELECT manifest_sha256 FROM snapshot').fetchone() != (knowledge.digest(raw),):
        raise ValueError('Index generation mismatch. Run build and check before using mod source routes.')
    return {entry['path']: entry['sha256'] for entry in json.loads(raw)['inputs']
            if is_mod_path(entry['path'])}

def packet_budget(value):
    try:
        budget = int(value)
    except ValueError:
        budget = 0
    if not knowledge.MIN_PACKET <= budget <= knowledge.MAX_PACKET:
        raise argparse.ArgumentTypeError(f'budget must be {knowledge.MIN_PACKET}..{knowledge.MAX_PACKET} UTF-8 bytes')
    return budget


def main():
    ap=argparse.ArgumentParser(description=__doc__); sp=ap.add_subparsers(dest='cmd',required=True)
    sp.add_parser('build'); sp.add_parser('check')
    sp.add_parser('metadata-build'); sp.add_parser('metadata-check')
    q=sp.add_parser('metadata-search'); q.add_argument('query', nargs='?', default='')
    q.add_argument('--capture', choices=('clean-menu','clean-ingame','modded-ingame'))
    q.add_argument('--lane', choices=('definition','instance'), default='definition')
    q.add_argument('--kind')
    q.add_argument('--class', dest='class_name')
    for command in ('metadata-detail', 'metadata-resolve'):
        q=sp.add_parser(command); q.add_argument('id')
        q.add_argument('--capture', choices=('clean-menu','clean-ingame','modded-ingame'))
        q.add_argument('--offset', type=int, default=0)
    q=sp.add_parser('metadata-code'); q.add_argument('id')
    q.add_argument('--capture', choices=('clean-menu','clean-ingame','modded-ingame'))
    q=sp.add_parser('search'); q.add_argument('query'); q.add_argument('--kind',choices=['cvar','doc','source','notes']); q.add_argument('--limit',type=int,default=5); q.add_argument('--chars',type=int,default=850)
    q=sp.add_parser('cvar'); q.add_argument('name')
    q=sp.add_parser('subsystem'); q.add_argument('query'); q.add_argument('--group',default='')
    q.add_argument('--role',choices=subsystem.ROLES); q.add_argument('--limit',type=int,default=5)
    q.add_argument('--offset',type=int,default=0)
    q=sp.add_parser('read'); q.add_argument('path'); q.add_argument('--line',type=int,default=1); q.add_argument('--lines',type=int,default=45)
    q=sp.add_parser('goal'); q.add_argument('query'); q.add_argument('--limit',type=int,choices=range(1,6),default=3)
    q=sp.add_parser('show'); q.add_argument('id'); q.add_argument('--target-build')
    q=sp.add_parser('history'); q.add_argument('query'); q.add_argument('--target-build')
    q.add_argument('--limit',type=int,choices=range(1,6),default=3)
    q=sp.add_parser('context'); q.add_argument('query'); q.add_argument('--target-build')
    q.add_argument('--budget',type=packet_budget,default=knowledge.OUTPUT_LIMIT)
    q.add_argument('--exclude',action='extend',nargs='+',default=[],metavar='ID')
    a=ap.parse_args()
    if a.cmd.startswith('metadata-'):
        import context_metadata as metadata
        if a.cmd == 'metadata-build' or not (ROOT / 'context/metadata-current.json').is_file():
            if not (ROOT / metadata.MANIFEST).is_file():
                raise ValueError(f'Missing metadata inputs: {metadata.MANIFEST}. '
                                 'See README.md for attaching a local corpus.')
        if a.cmd in ('metadata-build', 'metadata-check'):
            marker = metadata.build(ROOT) if a.cmd == 'metadata-build' else metadata.check(ROOT)
            print(f'Metadata {a.cmd[9:]} verified: {sum(marker["counts"].values())} original records; {marker["logical_sha256"]}')
        else:
            result = (metadata.search(ROOT, a.query, a.capture, a.lane, a.kind, a.class_name) if a.cmd == 'metadata-search'
                      else metadata.code_links(ROOT, a.id, a.capture) if a.cmd == 'metadata-code'
                      else metadata.detail(ROOT, a.id, a.capture, a.offset, a.cmd == 'metadata-resolve'))
            sys.stdout.buffer.write(result.encode('utf-8'))
        return
    if a.cmd=='build': build(); return
    if a.cmd=='check': raise SystemExit(check())
    if a.cmd=='read':
        if a.line<1 or not 1<=a.lines<=200: raise SystemExit('Use positive line and 1..200 lines')
        p = workspace_path(ROOT, a.path)
        result = knowledge.read_text(p, knowledge.READ_LIMIT)
        if result is None or not result[1]:
            raise ValueError('Source exceeds the read budget or changed during the read.')
        raw = result[0]
        if is_mod_path(a.path) and DB.is_file():
            with closing(connect()) as connection:
                expected = indexed_mod_sources(connection).get(a.path)
            if expected is not None and knowledge.digest(raw) != expected:
                raise ValueError(f'Source changed [{a.path}]. {knowledge.REBUILD}')
        for n,l in enumerate(raw.decode('utf-8', errors='replace').splitlines(),1):
            if a.line<=n<a.line+a.lines: print(f'{n}: {l}')
        return
    with closing(connect()) as c:
        if a.cmd == 'subsystem':
            print(subsystem.discover(ROOT, c, a.query, a.group, a.role, a.limit, a.offset))
        elif a.cmd in ('goal', 'show', 'history', 'context'):
            target = a.id if a.cmd == 'show' else a.query
            report = knowledge.query(ROOT, c, a.cmd, target, getattr(a, 'limit', 3),
                                     budget=getattr(a, 'budget', knowledge.OUTPUT_LIMIT),
                                     exclude=[key.casefold() for key in getattr(a, 'exclude', []) if key],
                                     target_build=getattr(a, 'target_build', None))
            sys.stdout.buffer.write((report + '\n').encode('utf-8'))
        elif a.cmd=='cvar':
            row=c.execute('SELECT * FROM cvars WHERE name=? COLLATE NOCASE',(a.name,)).fetchone()
            if not row: raise SystemExit('No exact match in supplied cache. Try search.')
            name,origin,value,help_,path,line=row
            print(f'{name} = {value}\nCache origin marker: {origin}; snapshot, not a live reading or access flag.\n{path}:{line}\n{help_}')
        else:
            if not 1<=a.limit<=30 or not 80<=a.chars<=6000: raise SystemExit('limit must be 1..30; chars 80..6000')
            terms=re.findall(r'[\w.]+',a.query)
            if not terms: raise SystemExit('Enter search terms')
            query=' AND '.join('"'+t+'"' for t in terms)
            sql='SELECT kind,title,path,line,snippet(search,4,"[", "]", " ... ",48) FROM search WHERE search MATCH ?'
            params=[query]
            if a.kind: sql+=' AND kind=?'; params.append(a.kind)
            sql+=' ORDER BY bm25(search),path,CAST(line AS INTEGER) LIMIT ?'; params.append(a.limit)
            rows=c.execute(sql,params).fetchall()
            mod_sources = indexed_mod_sources(c) if any(is_mod_path(row[2]) for row in rows) else {}
            source_check = knowledge.SourceCheck(ROOT)
            withheld = set()
            for kind,title,path,line,excerpt in rows:
                if is_mod_path(path):
                    state = source_check.status(path, mod_sources.get(path))
                    if state != 'verified':
                        if path not in withheld:
                            print(f'Source {state} [{path}]. {knowledge.REBUILD}')
                            withheld.add(path)
                        continue
                print(f'[{kind}] {title}\n{path}:{line}\n{excerpt[:a.chars]}\n')
            if not rows: print('No matches. Try fewer terms, a function name, or rg on context/*-index.tsv.')
if __name__=='__main__':
    try:
        main()
    except (OSError, ValueError, sqlite3.Error) as error:
        raise SystemExit(str(error)) from None
