"""Bounded, name-grounded exploration of CVar namespaces in the captured cache."""
from . import context_features as features
import collections
import hashlib
import json
import re


# These are entry points into existing namespaces, not an ontology of engine behavior.
# A member must match a complete namespace boundary. Incidental help-text mentions
# and similarly named controls in another subsystem are deliberately excluded.
SUBSYSTEMS = {
    'lumen': ('Lumen', ('r.Lumen.', 'r.LumenScene.')),
    'nanite': ('Nanite', ('r.Nanite.',)),
    'virtual-shadow-maps': ('Virtual Shadow Maps', ('r.Shadow.Virtual.',)),
    'texture-streaming': ('Texture streaming', ('r.Streaming.',)),
    'world-streaming': ('World streaming', ('s.LevelStreaming.', 's.AsyncLoading.', 'wp.Runtime.')),
    'volumetric-fog': ('Volumetric fog', ('r.VolumetricFog.', 'r.VolumetricFog')),
    'temporal-upscaling': ('Temporal upscaling', ('r.TSR.', 'r.TemporalAA.Upsampling', 'r.TemporalAA.Upscaler')),
}
ALIASES = {
    'lumen': (r'\blumen\b',), 'nanite': (r'\bnanite\b',),
    'virtual-shadow-maps': (r'\bvirtual shadow maps?\b', r'\bvsm\b'),
    'texture-streaming': (r'\btexture streaming\b',),
    'world-streaming': (r'\bworld streaming\b', r'\blevel streaming\b'),
    'volumetric-fog': (r'\bvolumetric fog\b',),
    'temporal-upscaling': (r'\btemporal upscal(?:e|ing)\b', r'\btsr\b'),
}
ROLES = ('feature', 'quality', 'performance', 'resource', 'debug', 'observation', 'unknown')
ROLE_ORDER = {role: n for n, role in enumerate(('feature', 'quality', 'resource', 'performance', 'unknown', 'observation', 'debug'))}
MAX_BYTES = 2500


def identify(query):
    """Return the single explicitly named supported subsystem key, or None for ambiguous/absent intent."""
    matches = [key for key, patterns in ALIASES.items()
               if any(re.search(pattern, query, re.I) for pattern in patterns)]
    return matches[0] if len(matches) == 1 else None


def role(name, help_):
    """Assign a heuristic CVar intent label from name/help, without runtime access or performance claims."""
    n = name.casefold(); h = help_.casefold()[:400]
    if re.search(r'(^|\.)(visualiz\w*|debug\w*|dump|drawdebug|show|stats?|tracecapture)(\.|$)', n) or re.search(r'\b(debug\w*|visualiz\w*|draw debug)\b', h):
        return 'debug'
    if re.search(r'\b(read.only|not writable|cannot be changed)\b', h):
        return 'observation'
    if re.search(r'(asynccompute|parallel|batch|updatefrequency|updatefactor|timeslice|throttle)', n):
        return 'performance'
    if re.search(r'(poolsize|pagepool|physicalpages|poolloadfactor|budgets?|memory|cachemax|pages?per|numclipmaps|maxresident|limitmb|sizeinmb|memorylimit)', n):
        return 'resource'
    if re.search(r'(quality|resolution|samples?|raycount|numrays|downsample|screenpercentage|mipbias|lodbias|lodscale|lodlevel|meshlod|gridpixelsize)', n):
        return 'quality'
    if re.search(r'(\.allow$|\.enable$|\.enabled$|\.use[a-z]|\.support$|\.method$)', n):
        return 'feature'
    return 'unknown'


def _rows(db, key):
    """Fetch a subsystem namespace from the CVar table and enforce exact terminal namespace boundaries."""
    label, prefixes = SUBSYSTEMS[key]
    clauses = ['lower(name) LIKE ?' for _ in prefixes]
    params = [prefix.casefold() + '%' for prefix in prefixes]
    rows = db.execute('SELECT name,value,help,path,line FROM cvars WHERE ' + ' OR '.join(clauses), params).fetchall()
    # SQL LIKE can match names beyond a terminal non-dot prefix; enforce boundaries.
    def member(name, prefix):
        """Test case-insensitive exact or dot-delimited namespace membership beyond SQL prefix matching."""
        name = name.casefold(); prefix = prefix.casefold()
        return name == prefix or name.startswith(prefix if prefix.endswith('.') else prefix + '.')
    return [(n, v, h, p, line, next(prefix for prefix in prefixes if member(n, prefix)))
            for n, v, h, p, line in rows if any(member(n, prefix) for prefix in prefixes)]


def _parts(name, prefix, key):
    """Split a namespace suffix into group components, keeping the LumenScene namespace under Scene."""
    suffix = name[len(prefix):]
    if key == 'lumen' and prefix.casefold() == 'r.lumenscene.':
        return ('Scene',) + tuple(suffix.split('.'))
    return tuple(suffix.split('.')) if suffix else ('General',)


def _selector(parts):
    """Join case-folded group components into a slash-delimited discovery selector."""
    return '/'.join(part.casefold() for part in parts)


def _limited(lines):
    """Fit complete report lines within MAX_BYTES, reserving a narrowing notice on truncation."""
    result = []
    notice = '… Output limit reached; select a group or role to narrow.'
    for line in lines:
        candidate = '\n'.join(result + [line]) + '\n'
        if len(candidate.encode()) > MAX_BYTES:
            while result and len(('\n'.join(result + [notice]) + '\n').encode()) > MAX_BYTES:
                result.pop()
            result.append(notice)
            break
        result.append(line)
    return '\n'.join(result)


def discover(root, db, query, group='', role_filter=None, limit=5, offset=0):
    """Return a bounded name-derived CVar subsystem overview with groups and candidates.

    Validate role, limit and group-page offset; verify manifest/database coupling
    and original cache hash before discovery. Group by namespace, rank by heuristic
    intent and offer source follow-ups with freshness notices. Values remain
    historical and membership/roles do not establish runtime behavior.
    """
    features.require_switch(root, 'subsystem_discovery')
    key = query if query in SUBSYSTEMS else identify(query)
    if not key:
        return 'No unambiguous supported CVar subsystem. Use goal, metadata-search, or a known symbol.'
    if role_filter and role_filter not in ROLES:
        raise ValueError('role must be one of: ' + ', '.join(ROLES))
    if not 1 <= limit <= 10:
        raise ValueError('limit must be 1..10')
    if offset < 0:
        raise ValueError('offset must be nonnegative')
    marker = (root / 'context/sources.json').read_bytes()
    manifest = json.loads(marker)
    if db.execute('SELECT manifest_sha256 FROM snapshot').fetchone() != (hashlib.sha256(marker).hexdigest(),):
        return 'Index generation mismatch. Run build and check before discovery.'
    source = next((x for x in manifest['inputs'] if x['path'] == 'reference/cvars/cvar-cache.tsv'), None)
    if not source or hashlib.sha256((root / source['path']).read_bytes()).hexdigest() != source['sha256']:
        return 'CVar cache changed since index build. Run build and check before discovery.'
    label, _ = SUBSYSTEMS[key]
    rows = _rows(db, key)
    selected = []
    for n, v, h, p, line, prefix in rows:
        parts = _parts(n, prefix, key)
        if group and not _selector(parts).startswith(group.casefold().strip('/') + '/') and _selector(parts) != group.casefold().strip('/'):
            continue
        r = role(n, h)
        if role_filter and r != role_filter:
            continue
        selected.append((n, v, h, p, line, parts, r))
    if group and not selected:
        return f'No records for {key}/{group}' + (f' with role {role_filter}.' if role_filter else '.')
    depth = len(group.strip('/').split('/')) if group else 0
    children = collections.defaultdict(list)
    for row in selected:
        parts = row[5]
        if len(parts) > depth:
            child = parts[:depth + 1]
            children[_selector(child)].append(row)
    head = f'{label} [{key}] | {len(selected)} CVar cache records'
    if group: head += f' | group {group}'
    if role_filter: head += f' | role {role_filter}'
    lines = [head, 'Name-derived membership and groups; role is a heuristic intent label, not tested behavior or mutability. Values are historical snapshots.',
             ('Source: reference/cvars/cvar-cache.tsv (indexed snapshot). Next: subsystem KEY --group SELECTOR [--role ROLE]'
              + ('; cvar EXACT_NAME.' if features.load(root)['switches']['cvar_lookup'] else '.')).replace('KEY', key)]
    if key == 'lumen':
        lines.append('Related research: context/knowledge/lumen-live-cvar-route.json; history Lumen.')
    elif key in ('nanite', 'virtual-shadow-maps', 'texture-streaming', 'volumetric-fog', 'temporal-upscaling'):
        from .context_knowledge import REBUILD, SourceCheck

        path = 'projects/FSRControlPanel/source/FSRControlPanel/Scripts/categories.lua'
        expected = next((item['sha256'] for item in manifest['inputs'] if item['path'] == path), None)
        state = SourceCheck(root).status(path, expected)
        if state == 'verified':
            lines.append(f'Broad implementation grouping: {path}.')
        else:
            lines.append(f'Source {state} [{path}]. {REBUILD}')
    counts = collections.Counter(row[6] for row in selected)
    lines.append('Roles: ' + ', '.join(f'{r} {counts[r]}' for r in ROLES if counts[r]))
    represented = set()
    if children:
        ordered = sorted(((selector, records) for selector, records in children.items() if len(records) > 1), key=lambda x: (-len(x[1]), x[0]))
        if ordered: lines.append('Groups (selector: count; representative):')
        for selector, group_rows in ordered[offset:offset+8]:
            representative = sorted(group_rows, key=lambda x: (ROLE_ORDER[x[6]], not bool(x[2]), len(x[0]), x[0]))[0]
            represented.add(representative[0])
            lines.append(f'  {selector}: {len(group_rows)}; {representative[0]} [{representative[6]}]')
        if len(ordered) > offset + 8: lines.append(f'  … {len(ordered)-offset-8} more groups; use --offset {offset+8}.')
        direct = len(selected) - sum(len(records) for records in children.values() if len(records) > 1)
        if direct: lines.append(f'{direct} direct controls appear in candidates or exact lookup.')
    ranked = sorted((row for row in selected if row[0] not in represented),
                    key=lambda x: (ROLE_ORDER[x[6]], not bool(x[2]), len(x[0]), x[0]))
    lines.append(f'Additional candidates (up to {limit} of {len(ranked)}; group representatives above):')
    for n, v, h, p, line, parts, r in ranked[:limit]:
        excerpt = re.sub(r'\s+', ' ', h).strip()[:90] or 'no cached help'
        lines.append(f'  {n} [{r}] = {v[:35]} — {excerpt}; {p}:{line}')
    return _limited(lines)
