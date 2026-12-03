"""Capture-scoped navigation caches for original JMAP and UObject observations.

Standard library only. Large-source hashing and resolution are explicit operations.
The independent generation leaves the authored catalog and its publication intact.
"""
import context_features as features
import contextlib
import collections
import hashlib
import json
import re
import sqlite3
import tempfile
from pathlib import Path

VERSION = 1
from context_unreal_engine import CORPUS, CAPTURES
MANIFEST = CORPUS + '/manifest.json'
LIMIT = 2500


def canonical(value):
    """Serialize a JSON value deterministically with sorted keys and compact Unicode-preserving output."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(raw):
    """Return the lowercase SHA-256 identity of projection or marker bytes."""
    return hashlib.sha256(raw).hexdigest()


def file_digest(path):
    """Stream a file in 1 MiB blocks and return its original-byte SHA-256 identity."""
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


class JSONStream:
    """Incrementally decode a text JSON stream while retaining one value and unread tail.

    Containers selected by container_records are iterated record by record; a
    single large value can still require a correspondingly large in-memory buffer.
    """
    def __init__(self, stream):
        """Initialize a text stream, empty buffer and standard-library raw JSON decoder."""
        self.stream, self.buffer, self.pos, self.eof = stream, '', 0, False
        self.decoder = json.JSONDecoder()

    def fill(self, amount=65536):
        """Discard the consumed prefix, append up to amount characters and update EOF state."""
        tail = self.stream.read(amount)
        self.buffer = self.buffer[self.pos:] + tail
        self.pos = 0
        self.eof = not tail

    def peek(self):
        """Skip whitespace and refill as needed; return the next character or an empty string at EOF."""
        while True:
            while self.pos < len(self.buffer) and self.buffer[self.pos].isspace():
                self.pos += 1
            if self.pos < len(self.buffer):
                return self.buffer[self.pos]
            if self.eof:
                return ''
            self.fill()

    def expect(self, char):
        """Consume one expected non-whitespace character or raise ValueError for malformed input."""
        if self.peek() != char:
            raise ValueError('Malformed JSON; expected ' + char)
        self.pos += 1

    def value(self):
        """Decode the next JSON value, refilling geometrically until complete.

        Delay accepting a number at a buffer boundary; raise ValueError if EOF leaves
        malformed or incomplete JSON. The returned value is materialized in memory.
        """
        self.peek()
        while True:
            try:
                value, end = self.decoder.raw_decode(self.buffer, self.pos)
                # A number can end at a chunk boundary; refill before accepting.
                if end == len(self.buffer) and not self.eof:
                    self.fill()
                    continue
                self.pos = end
                return value
            except json.JSONDecodeError:
                if self.eof:
                    raise ValueError('Malformed or incomplete JSON') from None
                # Geometric growth avoids reparsing a huge script/vtable every 64 KiB.
                self.fill(max(65536, len(self.buffer) - self.pos))


def container_records(path, target, array=False):
    """Yield (key, value) pairs from a named root-object container in a JSON file.

    Use None keys for array elements when array=True. Validate root keys, syntax,
    container presence and trailing content when the iterator is fully exhausted;
    partial iteration does not establish whole-document validity.
    """
    with path.open(encoding='utf-8') as stream:
        reader = JSONStream(stream)
        reader.expect('{')
        seen = set()
        while reader.peek() != '}':
            key = reader.value()
            if not isinstance(key, str) or key in seen:
                raise ValueError('Duplicate or invalid root key')
            seen.add(key)
            reader.expect(':')
            if key == target:
                reader.expect('[' if array else '{')
                closing = ']' if array else '}'
                first = True
                while reader.peek() != closing:
                    if not first:
                        reader.expect(',')
                    first = False
                    item_key = None if array else reader.value()
                    if not array:
                        reader.expect(':')
                    yield item_key, reader.value()
                reader.expect(closing)
            else:
                reader.value()
            if reader.peek() == '}':
                break
            reader.expect(',')
            if reader.peek() == '}':
                raise ValueError('Trailing comma')
        reader.expect('}')
        if reader.peek() or target not in seen:
            raise ValueError('Missing container or trailing JSON')


def safe_path(root, relative):
    """Resolve an artifact path within root or raise ValueError on a resolved escape."""
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Artifact outside workspace')
    return path


def selected(root):
    """Return validated manifest associations for supported legacy JMAP/UObject captures.

    Require all three configured JMAP captures; expose absent object dumps later
    as coverage gaps. Reject duplicate/mismatched/unknown associations and selected
    files without manifest entries. Alternative consolidation layouts are unsupported.
    """
    records = []
    for _, entry in container_records(root / MANIFEST, 'artifacts', array=True):
        if not isinstance(entry, dict):
            raise ValueError('Malformed manifest artifact')
        destination = entry.get('destination', '')
        if re.fullmatch(r'builds/unverified-captures/captures/[^/]+/(reflection.jmap|objects.txt)', destination):
            if entry.get('capture') not in CAPTURES:
                raise ValueError('Unknown selected capture')
            if destination.split('/')[-2] != entry['capture'] or entry.get('category') != 'capture':
                raise ValueError('Mismatched capture association')
            if not re.fullmatch('[0-9a-f]{64}', entry.get('sha256', '')) or not isinstance(entry.get('size'), int):
                raise ValueError('Invalid artifact identity')
            records.append(dict(entry, path=CORPUS + '/' + destination))
    keys = [(x['capture'], Path(x['path']).name) for x in records]
    if len(keys) != len(set(keys)):
        raise ValueError('Duplicate selected association')
    # All three JMAPs are required. Missing object captures remain explicit coverage gaps.
    if not all((capture, 'reflection.jmap') in keys for capture in CAPTURES):
        raise ValueError('Missing required JMAP association')
    for capture in CAPTURES:
        for name in ('reflection.jmap','objects.txt'):
            path = root / CORPUS / 'builds/unverified-captures/captures' / capture / name
            if path.exists() and (capture, name) not in keys:
                raise ValueError('Selected input has no manifest association: ' + str(path))
    return sorted(records, key=lambda x: x['path'])


def category(path, record):
    """Classify a source object by recorded type/path, preserving unknowns and default-object distinctions."""
    kind = record.get('type')
    if re.split(r'[.:/]', path)[-1].startswith('Default__'):
        return 'default-object'
    if kind in ('Class', 'BlueprintGeneratedClass', 'WidgetBlueprintGeneratedClass', 'AnimBlueprintGeneratedClass'):
        return 'class'
    if kind in ('Function', 'DelegateFunction', 'SparseDelegateFunction'):
        return 'function'
    if kind in ('ScriptStruct', 'Struct', 'UserDefinedStruct'):
        return 'struct'
    if kind in ('Enum', 'UserDefinedEnum'):
        return 'enum'
    if kind == 'EnumEntry':
        return 'enum-entry'
    if kind == 'Package':
        return 'package'
    if kind and kind.endswith('Property'):
        return 'property'
    if path.startswith('/Game/') and kind == 'AkAudioEvent':
        return 'asset'
    return 'unknown'


def jmap_records(path):
    """Yield JMAP object paths, definition values and escaped JSON-pointer locators.

    Reject malformed/duplicate object paths and malformed ordered properties.
    Source-visible definitions do not establish runtime availability or behavior.
    """
    seen = set()
    for key, value in container_records(path, 'objects'):
        if not isinstance(key, str) or not isinstance(value, dict) or not isinstance(value.get('type'), str):
            raise ValueError('Malformed JMAP object')
        if key in seen:
            raise ValueError('Duplicate JMAP object path: ' + key)
        seen.add(key)
        props = value.get('properties', [])
        if not isinstance(props, list) or any(not isinstance(p, dict) or not isinstance(p.get('name'), str) for p in props):
            raise ValueError('Malformed ordered properties: ' + key)
        yield key, value, {'pointer': '/objects/' + key.replace('~', '~0').replace('/', '~1')}


OBJECT = re.compile(rb'^\[([0-9A-Fa-f]+)\] (\S+) (.*?) ((?:\[[^\]]*\]\s*)+)\r?\n?$')
FIELD = re.compile(rb'\[([^:\]]+): ([^\]]*)\]')


def object_record(raw, line, enum_owner=None):
    """Parse one original UObject byte line into an observation dictionary.

    Preserve addressless properties and enum entries with explicit unresolved
    identity/context; enum_owner associates addressless enum values. Raise ValueError
    with the source line for unsupported formatting.
    """
    enum_entry = re.fullmatch(rb'\[0+\] (\S+) ((?:\[[^\]]*\]\s*)+)\r?\n?', raw)
    if enum_entry and b'[v: ' in enum_entry[2]:
        return {'address': None, 'type': 'EnumEntry', 'path': enum_entry[1].decode(),
                'fields': {k.decode(): v.decode() for k,v in FIELD.findall(enum_entry[2])},
                'owner': enum_owner, 'line':line, 'unresolved':'no object address; enum value observation'}
    match = OBJECT.fullmatch(raw)
    if not match:
        # The original generator emits some nested properties without an address.
        orphan = re.fullmatch(rb'(\w+Property) (\S+)\r?\n?', raw)
        if not orphan:
            raise ValueError(f'Malformed UObject line {line}')
        return {'address': None, 'type': orphan[1].decode(), 'path': orphan[2].decode(),
                'fields': {}, 'unresolved': 'address absent in original', 'line': line}
    address, kind, name, fields = match.groups()
    return {'address': address.decode().lower(), 'type': kind.decode(),
            'path': name.decode('utf-8'),
            'fields': {k.decode(): v.decode() for k, v in FIELD.findall(fields)}}


def object_records(path):
    """Yield UObject observations with original line/byte spans and capture-local enum-owner context."""
    offset = 0
    enum_owner = None
    with path.open('rb') as stream:
        for line, raw in enumerate(stream, 1):
            start, offset = offset, offset + len(raw)
            if not raw.strip():
                continue
            record = object_record(raw, line, enum_owner)
            locator = {'line': line, 'byte': start, 'length': len(raw)}
            if record['type'] == 'EnumEntry':
                locator['enum_owner'] = enum_owner
            else:
                enum_owner = record['path'] if record['type'] == 'Enum' else None
            yield record['path'], record, locator


def identity(path, record, capture, source):
    """Return a qualified definition ID or a capture-scoped observation ID.

    Use address or recorded line for UObject/unknown/asset/default-object identity;
    raise ValueError when no capture-local identity is available.
    """
    kind = category(path, record)
    if source == 'uobject' or kind in ('unknown', 'asset', 'default-object'):
        address = record.get('address')
        if not address:
            if 'line' not in record:
                raise ValueError('Missing capture-scoped identity: ' + path)
            address = 'line-' + str(record['line'])
        return f'{source}:{capture}:{address.lower()}'
    return kind + ':' + path


def validate_inputs(root, entries):
    """Verify original artifact sizes and SHA-256 identities against selected manifest entries."""
    for entry in entries:
        path = safe_path(root, entry['path'])
        if path.stat().st_size != entry['size'] or file_digest(path) != entry['sha256']:
            raise ValueError('Original input differs from corpus manifest: ' + entry['path'])


def logical_projection(db):
    """Hash deterministically ordered definition/observation, address and membership projection rows."""
    logical = hashlib.sha256()
    for sql in (
        'SELECT id,capture,source,digest,artifact,locator FROM records ORDER BY id,capture,source',
        'SELECT capture,address,path FROM addresses ORDER BY capture,address',
        'SELECT id,capture,class_name,class_address FROM membership ORDER BY id,capture',
    ):
        for row in db.execute(sql):
            logical.update((canonical(list(row)) + '\n').encode())
    return logical.hexdigest()


def build(root):
    """Build and publish an independent metadata generation from selected original artifacts.

    Acquire a nonblocking flock, verify originals before/after extraction, preserve
    property variants and capture-local addresses, then check SQLite integrity.
    Publish an immutable generation and atomically replace its pointer; return its
    marker. Reject concurrent builders, changing inputs and duplicate identities.
    This requires the supported legacy corpus, not a running game.
    """
    out = root / 'context'
    out.mkdir(exist_ok=True)
    lock = out / '.metadata-build.lock'
    # flock releases even on interruption; the lock file is not execution state.
    import fcntl
    with lock.open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Metadata builder already running') from None
        manifest_hash = file_digest(root / MANIFEST)
        entries = selected(root)
        validate_inputs(root, entries)
        with tempfile.TemporaryDirectory(dir=out, prefix='.metadata-stage-') as temp:
            stage = Path(temp)
            db = sqlite3.connect(stage / 'metadata.sqlite3')
            try:
                db.executescript('''
                    CREATE TABLE records(id TEXT, capture TEXT, source TEXT, path TEXT, kind TEXT,
                        payload TEXT, digest TEXT, artifact TEXT, locator TEXT,
                        PRIMARY KEY(id,capture,source));
                    CREATE TABLE addresses(capture TEXT,address TEXT,path TEXT,PRIMARY KEY(capture,address));
                    CREATE TABLE membership(id TEXT,capture TEXT,class_name TEXT,class_address TEXT);
                ''')
                counts = {}
                for entry in entries:
                    path = safe_path(root, entry['path'])
                    source = 'jmap' if path.suffix == '.jmap' else 'uobject'
                    count = 0
                    adapter = jmap_records if source == 'jmap' else object_records
                    for name, record, locator in adapter(path):
                        payload = canonical(record)
                        identifier = identity(name, record, entry['capture'], source)
                        try:
                            db.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)', (
                                identifier, entry['capture'], source, name, category(name, record), payload,
                                digest(payload.encode()), entry['path'], canonical(locator)))
                        except sqlite3.IntegrityError:
                            raise ValueError(f'Duplicate identity {identifier}: {entry["path"]} {locator}') from None
                        if source == 'uobject' and record['address']:
                            db.execute('INSERT INTO addresses VALUES(?,?,?)', (entry['capture'], record['address'], name))
                        if source == 'uobject':
                            db.execute('INSERT INTO membership VALUES(?,?,?,?)', (identifier,entry['capture'],record['type'],record['fields'].get('c','').lower()))
                        if source == 'jmap':
                            name_counts = collections.Counter(p['name'] for p in record.get('properties', []))
                            occurrences = collections.Counter()
                            for position, prop in enumerate(record.get('properties', [])):
                                ppath = name + ':' + prop['name']
                                occurrence = occurrences[prop['name']]
                                occurrences[prop['name']] += 1
                                extra = {'owner': name}
                                if name_counts[prop['name']] > 1:
                                    ppath += '#' + str(occurrence)
                                    extra['same_name_occurrence'] = occurrence
                                pdata = canonical(dict(prop, **extra))
                                plocator = dict(locator, pointer=locator['pointer'] + '/properties/' + str(position))
                                try:
                                    db.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)', (
                                        'property:' + ppath, entry['capture'], source, ppath, 'property', pdata,
                                        digest(pdata.encode()), entry['path'], canonical(plocator)))
                                except sqlite3.IntegrityError:
                                    raise ValueError(f'Duplicate property {ppath}: {entry["path"]} {plocator}') from None
                        count += 1
                    if not count:
                        raise ValueError('Empty selected artifact: ' + entry['path'])
                    counts[entry['path']] = count
                    entry['mtime_ns'] = path.stat().st_mtime_ns
                db.executescript('''CREATE INDEX record_path ON records(path COLLATE NOCASE);
                    CREATE INDEX record_lane ON records(source,kind);
                    CREATE INDEX member_class ON membership(class_name,capture);
                    CREATE INDEX member_address ON membership(class_address,capture);
                    CREATE VIRTUAL TABLE names USING fts5(path,content='records',content_rowid='rowid',tokenize='trigram');
                    INSERT INTO names(names) VALUES('rebuild');''')
                # Rehash after extraction; a moving input can never publish a mixed snapshot.
                validate_inputs(root, entries)
                if file_digest(root / MANIFEST) != manifest_hash or selected(root) != [{k:v for k,v in e.items() if k != 'mtime_ns'} for e in entries]:
                    raise ValueError('Corpus manifest changed during extraction')
                marker = {'adapter': VERSION, 'manifest_sha256': manifest_hash, 'inputs': entries,
                          'manifest_stat': [root.joinpath(MANIFEST).stat().st_size, root.joinpath(MANIFEST).stat().st_mtime_ns],
                          'publication': stage.name,
                          'counts': counts, 'projection_rows': db.execute('SELECT count(*) FROM records').fetchone()[0],
                          'logical_sha256': logical_projection(db),
                          'missing': [c + '/objects.txt' for c in CAPTURES if not any(e['capture'] == c and e['path'].endswith('/objects.txt') for e in entries)]}
                raw = (canonical(marker) + '\n').encode()
                db.execute('CREATE TABLE generation(sha256 TEXT)')
                db.execute('INSERT INTO generation VALUES(?)', (digest(raw),))
                db.commit()
                if db.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                    raise ValueError('Invalid staged database')
            finally:
                db.close()
            # Publish immutable generations. A crash before pointer replacement leaves the old one usable.
            generation = out / ('metadata-' + digest(raw))
            stage.rename(generation)
            pointer = out / '.metadata-current.tmp'
            pointer.write_bytes(raw)
            pointer.replace(out / 'metadata-current.json')
    return marker


@contextlib.contextmanager
def snapshot(root):
    """Yield a read-only (SQLite connection, marker) for the selected metadata generation.

    Check adapter version and pointer/database coupling; close the connection on
    exit. This does not deep-hash originals or verify every projected payload.
    """
    pointer = root / 'context/metadata-current.json'
    if not pointer.exists():
        raise ValueError('Run: python3 tools/context_index.py metadata-build')
    if pointer.stat().st_size > 2 * 1024 * 1024:
        raise ValueError('Generation metadata exceeds verification budget')
    raw = pointer.read_bytes()
    marker = json.loads(raw)
    if marker['adapter'] != VERSION:
        raise ValueError('Adapter changed; metadata-build required')
    path = root / 'context' / ('metadata-' + digest(raw)) / 'metadata.sqlite3'
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
    try:
        if db.execute('SELECT sha256 FROM generation').fetchone() != (digest(raw),):
            raise ValueError('Metadata generation mismatch; metadata-build required')
        db.row_factory = sqlite3.Row
        yield db, marker
    finally:
        db.close()


def check(root):
    """Deep-check metadata manifest associations, original hashes and projection integrity.

    Verify logical rows, payload digests and SQLite integrity and return the marker.
    Raise ValueError on drift; no runtime behavior or installed-build compatibility
    is established by this verification.
    """
    with snapshot(root) as (db, marker):
        entries = selected(root)
        previous = [{k:v for k,v in e.items() if k != 'mtime_ns'} for e in marker['inputs']]
        if file_digest(root / MANIFEST) != marker['manifest_sha256'] or entries != previous:
            raise ValueError('Corpus manifest/selected associations changed; metadata-build required')
        validate_inputs(root, entries)
        if logical_projection(db) != marker['logical_sha256'] or db.execute('SELECT count(*) FROM records').fetchone()[0] != marker['projection_rows']:
            raise ValueError('Projection changed; metadata-build required')
        for row in db.execute('SELECT payload,digest FROM records'):
            if digest(row['payload'].encode()) != row['digest']:
                raise ValueError('Projection payload changed')
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Invalid projection')
        return marker


def status(root, marker):
    """Return manifest/input paths whose recorded sizes or mtimes drift; do not hash original bytes."""
    drift = []
    try:
        stat = (root / MANIFEST).stat()
        if [stat.st_size, stat.st_mtime_ns] != marker['manifest_stat']:
            drift.append(MANIFEST)
    except OSError:
        drift.append(MANIFEST)
    for entry in marker['inputs']:
        try:
            stat = safe_path(root, entry['path']).stat()
            if stat.st_size != entry['size'] or stat.st_mtime_ns != entry['mtime_ns']:
                drift.append(entry['path'])
        except OSError:
            drift.append(entry['path'])
    return drift


def header(marker, drift, deep=False):
    """Format coverage, verification scope, missing-input and drift caveats for a metadata report."""
    return (('Indexed snapshot; explicit original verification scope below. ' if deep else 'Indexed snapshot; original bytes unchecked this query. ') + 'Corpus coverage unchecked.\n'
            f'Full verification identity: {digest((canonical(marker) + chr(10)).encode())}\n'
            'Historical build association unverified; behavior unknown. Loaded observations are incomplete.\n'
            f'Missing inputs: {", ".join(marker["missing"]) or "none"}.\n' +
            ('Source drift; current-source pointers withheld. Run metadata-check / metadata-build.\n' if drift else ''))


def checked_payload(row):
    """Decode a projection payload after verifying its recorded checksum, or raise ValueError."""
    if digest(row['payload'].encode()) != row['digest']:
        raise ValueError('Projection record checksum mismatch')
    return json.loads(row['payload'])


def search(root, query, capture=None, lane='definition', kind=None, class_name=None):
    """Return bounded ranked metadata-name matches in the definition or instance lane.

    Filter capture/kind and optional instance class membership; prefer exact
    qualified/short names over broader token matches. Report stat drift without
    deep-hashing originals. Class membership requires the instance lane and is
    capture-local address association, not a dependency or execution edge.
    """
    features.require_switch(root, 'metadata_retrieval')
    tokens = re.findall(r'[a-z0-9]+', re.sub(r'([a-z])([A-Z])', r'\1 \2', query).lower())
    if not tokens and not class_name:
        raise ValueError('Enter a symbol or path')
    if class_name and lane != 'instance':
        raise ValueError('Class membership requires --lane instance')
    with snapshot(root) as (db, marker):
        drift = status(root, marker)
        sql = 'SELECT id,capture,path,kind,digest FROM records WHERE source=?'
        params = ['jmap' if lane == 'definition' else 'uobject']
        if capture:
            sql += ' AND capture=?'; params.append(capture)
        if kind:
            sql += ' AND kind=?'; params.append(kind)
        elif lane == 'definition':
            sql += " AND kind IN ('class','function','struct','enum','package')"
        if class_name:
            sql += ''' AND (id,capture) IN (SELECT m.id,m.capture FROM membership m
                LEFT JOIN addresses a ON a.capture=m.capture AND a.address=m.class_address
                WHERE m.class_name=? OR a.path=?)'''
            params.extend([class_name,class_name])
        long_tokens = [token for token in tokens if len(token) >= 3]
        if long_tokens:
            # One FTS intersection avoids materializing a huge set for each broad term.
            sql += ' AND rowid IN (SELECT rowid FROM names WHERE names MATCH ?)'
            params.append(' AND '.join('"' + token + '"' for token in long_tokens))
        for token in tokens:
            if len(token) < 3:
                sql += ' AND lower(path) LIKE ?'; params.append('%' + token + '%')
        def rank(path):
            """Rank qualified/short exact names ahead of short-name token-prefix and remaining matches."""
            short = re.split(r'[.:/]', path)[-1]
            words = re.findall(r'[a-z0-9]+', re.sub(r'([a-z])([A-Z])', r'\1 \2', short).lower())
            return 0 if path.casefold() == query.casefold() else 1 if short.casefold() == query.casefold() else 2 if all(any(w.startswith(t) for w in words) for t in tokens) else 3
        db.create_function('metadata_rank',1,rank,deterministic=True)
        rows = db.execute('SELECT id,path,kind,group_concat(capture) AS captures,count(distinct digest) AS variants FROM (' + sql + ') GROUP BY id ORDER BY metadata_rank(path),length(path),path,id LIMIT 5',params).fetchall()
        output = header(marker, drift)
        included = 0
        for row in rows:
            item = f'{row["id"]}\n  {row["kind"]}; captures: {",".join(sorted(row["captures"].split(",")))}; variants: {row["variants"]}\n'
            if lane == 'instance':
                item += '  ' + row['path'] + '\n'
            if len((output + item).encode()) > LIMIT - 100 or included == 5:
                break
            output += item; included += 1
        output += f'{included} entries. Use metadata-detail ID --capture CAPTURE.\n'
        if not rows:
            output += 'No indexed match; this does not establish absence from the game.\n'
        return output


def code_links(root, identifier, capture=None):
    """Navigate one captured metadata ID to selected exact Lua literal references.

    Require capture disambiguation and refuse source routes on metadata stat drift.
    Distinguish related Default__ literals from class paths; verify selected Lua
    hashes through the literal-reference helper. Return bounded static leads,
    not proof of execution, object availability or runtime behavior.
    """
    features.require_switch(root, 'code_links')
    from context_code_refs import references

    with snapshot(root) as (db, marker):
        drift = status(root, marker)
        rows = db.execute('SELECT path,capture FROM records WHERE id=?' +
                          (' AND capture=?' if capture else '') + ' ORDER BY capture',
                          (identifier, capture) if capture else (identifier,)).fetchall()
        if not rows:
            raise ValueError('No indexed ID in selected capture')
        if len(rows) != 1:
            return header(marker, drift) + 'Select --capture: ' + ', '.join(row['capture'] for row in rows) + '\n'
        if drift:
            return header(marker, drift) + 'Original input drift; rebuild before using source routes.\n'
        path = rows[0]['path']
        candidates = [path]
        if '.Default__' not in path and path.startswith('/Script/') and ':' not in path:
            package, name = path.rsplit('.', 1)
            candidates.append(package + '.Default__' + name)
        found = {(rel, line, kind, literal) for literal in candidates
                 for rel, line, kind in references(root, literal)}
        result = header(marker, drift) + f'{identifier} [capture: {rows[0]["capture"]}]\n'
        result += 'Static literal references only; no execution, object availability or behavior inferred.\n'
        if len(candidates) > 1 and any(literal == candidates[1] for _, _, _, literal in found):
            result += 'Default__ literal is a related object path, distinct from the indexed class definition.\n'
        for rel, line, kind, literal in sorted(found):
            entry = f'{rel}:{line} ({kind}; literal {literal})\n'
            if len((result + entry).encode()) > LIMIT - 300:
                break
            result += entry
        if not found:
            result += 'No exact selected production Lua literal; computed and dynamic references remain unresolved.\n'
        else:
            kinds = {kind for _, _, kind, _ in found}
            contracts = {
                'StaticFindObject': 'staticfindobject.md', 'engine.find': 'staticfindobject.md',
                'FindFirstOf': 'findfirstof.md', 'FindAllOf': 'findallof.md',
                'RegisterHook': 'registerhook.md',
            }
            footer = []
            for page in sorted({contracts[kind] for kind in kinds if kind in contracts}):
                footer.append('API contract: reference/ue4ss/docs/lua-api/global-functions/' + page)
            if 'engine.find' in kinds:
                footer.append('engine.find wrapper: projects/FSRControlPanel/source/FSRControlPanel/Scripts/engine.lua:33.')
            if kinds == {'path field'}:
                footer.append('Path field only; inspect its consumer before choosing an API contract.')
            footer.append('Verify installed API availability and thread context.')
            for line in footer:
                if len((result + line + '\n').encode()) <= LIMIT:
                    result += line + '\n'
        return result


def detail(root, identifier, capture=None, offset=0, resolve=False):
    """Return a checksummed metadata record page and capture-local address resolutions.

    Offset is a character position in canonical JSON. Require capture selection
    for variants; with resolve=True additionally hash the original artifact,
    independently extract the selected original and compare its projection digest.
    Otherwise use recorded projection plus stat drift checks and withhold stale
    locators. Raise on invalid offsets, identities, checksums or original mismatch;
    deep resolution still proves captured bytes rather than live behavior.
    """
    features.require_switch(root, 'metadata_retrieval')
    if offset < 0:
        raise ValueError('Offset must be nonnegative')
    with snapshot(root) as (db, marker):
        drift = status(root, marker)
        rows = db.execute('SELECT * FROM records WHERE id=?' + (' AND capture=?' if capture else '') + ' ORDER BY capture', (identifier, capture) if capture else (identifier,)).fetchall()
        if not rows:
            raise ValueError('No indexed ID in selected capture')
        if len(rows) != 1:
            return header(marker, drift) + 'Select --capture: ' + ', '.join(r['capture'] for r in rows) + '\n'
        row = rows[0]; record = checked_payload(row)
        entry = next(e for e in marker['inputs'] if e['path'] == row['artifact'])
        locator = json.loads(row['locator'])
        scope = 'Published projection record checksum verified.'
        if resolve:
            # Explicit deep operation hashes original bytes, then independently extracts the record.
            path = safe_path(root, row['artifact'])
            if file_digest(path) != entry['sha256']:
                raise ValueError('Original bytes differ; metadata-build required')
            if row['source'] == 'uobject':
                with path.open('rb') as stream:
                    stream.seek(locator['byte']); raw = stream.read(locator['length'])
                original = object_record(raw, locator['line'], locator.get('enum_owner'))
            else:
                pointer = locator['pointer'].split('/')[2:]
                key = pointer[0].replace('~1', '/').replace('~0', '~')
                original = None
                for name, value, _ in jmap_records(path):
                    if name == key:
                        original = value
                if original is None:
                    raise ValueError('Original JSON Pointer missing')
                if len(pointer) > 1:
                    owner = key
                    properties = original['properties']
                    position = int(pointer[2]); prop = properties[position]
                    extra = {'owner': owner}
                    if sum(p['name'] == prop['name'] for p in properties) > 1:
                        extra['same_name_occurrence'] = sum(p['name'] == prop['name'] for p in properties[:position])
                    original = dict(prop, **extra)
            if digest(canonical(original).encode()) != row['digest'] or file_digest(path) != entry['sha256']:
                raise ValueError('Original record differs from indexed projection')
            scope = 'Original artifact SHA-256 and selected original record verified this deep operation.'
        extra = {}
        if row['source'] == 'uobject':
            for field in ('c', 'or', 'owr'):
                address = record['fields'].get(field)
                if address:
                    found = db.execute('SELECT path FROM addresses WHERE capture=? AND address=?', (row['capture'], address.lower())).fetchone()
                    extra[field] = found[0] if found else 'unresolved in this capture: ' + address
        data = canonical({'record': record, 'capture_address_resolution': extra})
        # Offset is a character position in canonical JSON; chunks reconstruct every field exactly.
        if offset > len(data):
            raise ValueError('Offset exceeds record')
        prefix = header(marker, drift, resolve) + scope + '\n'
        if not drift or resolve:
            prefix += canonical({'artifact': row['artifact'], 'capture': row['capture'], 'sha256':entry['sha256'], 'locator':locator}) + '\n'
        else:
            prefix += 'Original locator withheld until full check/rebuild.\n'
        if row['source'] == 'jmap':
            prefix += canonical({'type':record.get('type'), 'owner':record.get('owner',record.get('outer')),
                                 'super':record.get('super_struct'), 'properties':len(record.get('properties',[])),
                                 'enum_entries':len(record.get('names',[]))}) + '\n'
        room = LIMIT - len(prefix.encode()) - 100
        if room < 100:
            raise ValueError('Locator exceeds output budget')
        chunk = data[offset:].encode()[:room].decode('utf-8', errors='ignore')
        end = offset + len(chunk)
        suffix = f'\nnext-offset: {end}' if end < len(data) else '\nend-of-record'
        return prefix + chunk + suffix + '\n'
