"""Optional Unreal Engine adapter with STALKER 2 corpus and mod defaults.

The engineering workflow does not discover these inputs or register these commands.
Domain algorithms live in context_metadata, context_subsystem and
context_research_routes; this module supplies their shared workspace defaults
and implements historical CVar cache indexing, validation and rendering.
"""

from . import context_features as features
import collections
import json
import os
import re
from pathlib import Path

from .context_paths import is_mod_path, mod_root, workspace_path
from . import context_knowledge as knowledge
from .context_knowledge import read_text, digest, REBUILD

CVAR_CACHE = 'reference/cvars/cvar-cache.tsv'
CORPUS = 'reference/game-metadata/stalker2'
CAPTURES = ('clean-menu', 'clean-ingame', 'modded-ingame')
SOURCE_FILES = tuple('projects/FSRControlPanel/source/FSRControlPanel/Scripts/' + name + '.lua'
                     for name in ('main', 'panel', 'engine', 'fsr_properties', 'rex_properties'))
SKIP_DIRECTORIES = frozenset({'archives', 'build', 'vendor', 'private', 'node_modules', '__pycache__'})


def unescape(value):
    """Decode literal tab, newline, carriage-return and backslash escapes in cache cells."""
    return re.sub(r'\\([trn\\])', lambda match: {
        't': '\t', 'r': '\r', 'n': '\n', '\\': '\\',
    }[match[1]], value)


def cache_rows(lines, *, wanted=None):
    """Decode full-cache rows, or only selected names for a local author check."""
    for number, line in enumerate(lines, 1):
        if not line or line.startswith('#'):
            continue
        cells = line.split('\t', 3)
        if wanted is not None and unescape(cells[0]) not in wanted:
            continue
        knowledge.require(len(cells) == 4, f'Malformed cache row {number}')
        yield (*map(unescape, cells), number)


def create_cvar_table(db):
    """Create the optional exact-name CVar table on the supplied SQLite connection."""
    db.execute('CREATE TABLE cvars(name TEXT PRIMARY KEY, origin TEXT, value TEXT, help TEXT, path TEXT, line INTEGER)')


def index_cvars(db, lines):
    """Insert decoded cache rows into CVar and search tables; return the row count. Malformed rows raise ValueError."""
    count = 0
    for name, origin, value, help_text, number in cache_rows(lines):
        db.execute('INSERT INTO cvars VALUES(?,?,?,?,?,?)',
                   (name, origin, value, help_text, CVAR_CACHE, number))
        db.execute('INSERT INTO search VALUES(?,?,?,?,?)',
                   ('cvar', name, CVAR_CACHE, number, help_text))
        count += 1
    assert db.execute('SELECT count(*) FROM cvars').fetchone()[0] == count
    return count


def cvar_prefixes(db):
    """Return a TSV of top-level CVar prefixes ranked by frequency in the indexed cache."""
    counts = collections.Counter(name.split('.')[0] for name, in
                                 db.execute('SELECT name FROM cvars ORDER BY line'))
    return 'Prefix\tCount\n' + ''.join(f'{key}\t{count}\n' for key, count in counts.most_common())


def cvar_names(record):
    """Return a record's exact CVar names after validating strings and uniqueness; raise ValueError on invalid names."""
    names = record['cvars']
    knowledge.sequence(names, knowledge.string)
    knowledge.require(len(set(names)) == len(names), 'duplicate exact CVar name')
    return names


def validate_cvars(record, db, indexed_sources):
    """Validate exact cached names and attach indexed source hashes to the record; raise ValueError for unknown names."""
    record['cvar_sources'] = {}
    for name in cvar_names(record):
        row = db.execute('SELECT path FROM cvars WHERE name = ?', (name,)).fetchone()
        knowledge.require(row is not None, f'unknown exact CVar name {name}')
        path = row[0]
        record['cvar_sources'][path] = indexed_sources[path]['sha256']


def author_cvars(root, db, paths):
    """Prepare only the selected records' CVar dependencies, without publication."""
    wanted = set()
    for path in paths:
        record = json.loads(path.read_text(encoding='utf-8'))
        if (isinstance(record, dict) and str(record.get('id', '')).startswith('capability:')
                and 'cvars' in record):
            try:
                wanted.update(cvar_names(record))
            except ValueError as error:
                raise ValueError(f'{path.relative_to(root)}: {error}') from error
    create_cvar_table(db)
    if not wanted:
        return {}
    raw = workspace_path(root, CVAR_CACHE).read_bytes()
    for name, origin, value, help_text, number in cache_rows(
            raw.decode('utf-8-sig', errors='replace').splitlines(), wanted=wanted):
        db.execute('INSERT INTO cvars VALUES(?,?,?,?,?,?)',
                   (name, origin, value, help_text, CVAR_CACHE, number))
    return {CVAR_CACHE: {'sha256': digest(raw)}}


def cvar_reference(root, name):
    """Resolve an exact cached name to a pinned literal reference and source line.

    Require reference and CVar policy switches, read within the citation limit,
    and decode selected rows with the existing cache parser. Choose a unique
    printable original field, preferring the name then help, because citation
    anchors cannot contain TSV delimiters. Reject absent/duplicate names or
    fields that cannot locate this row uniquely. Strictly re-read the original
    to verify its digest before returning. No index or live engine is required.
    """
    features.require_switch(root, 'references')
    features.require_switch(root, 'cvar_lookup')
    knowledge.string(name)
    path = workspace_path(root, CVAR_CACHE)
    result = read_text(path, knowledge.READ_LIMIT)
    knowledge.require(result is not None, f'cited text exceeds {knowledge.READ_LIMIT} bytes: {CVAR_CACHE}')
    raw, complete = result
    knowledge.require(complete, f'cited text changed during read: {CVAR_CACHE}')
    lines = raw.decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    rows = list(cache_rows(lines, wanted={name}))
    knowledge.require(rows, f'unknown exact CVar name {name}')
    knowledge.require(len(rows) == 1, f'duplicate exact CVar name {name}')
    number = rows[0][-1]
    cells = lines[number - 1].split('\t', 3)
    anchor = next((cells[index] for index in (0, 3, 1, 2)
                   if cells[index].strip() and cells[index].isprintable()
                   and knowledge.anchor_line(raw, cells[index]) == number), None)
    knowledge.require(anchor is not None,
                      f'no unique printable literal field for CVar {name} in {CVAR_CACHE}:{number}')
    reference = {'path': CVAR_CACHE, 'anchor': anchor, 'sha256': digest(raw)}
    _, _, line = knowledge.inspect_reference(root, reference, pinned=True, strict=True)
    return reference, line


def cvar_details(item, db, check):
    """Render curated historical CVar mappings with source checks and locators, without claiming live values."""
    features.require_switch(check.root, 'cvar_lookup')
    lines = []
    for name in item['cvars']:
        origin, value, help_text, path, line = db.execute(
            'SELECT origin, value, help, path, line FROM cvars WHERE name = ?', (name,)
        ).fetchone()
        state = check.status(path, item['cvar_sources'][path])
        if state != 'verified':
            lines.append(f'CVar source {state} [{path}]. {REBUILD}')
            continue
        locator = f'{path}:{line}'
        check.locators.add(locator)
        lines.extend((
            f"CVar mapping rule: exact name {name} (curated by {item['id']}).",
            f"Cache snapshot: {value or '(empty)'}. Origin marker: {origin or '(empty)'}. "
            'Live value and engine access flags are unverified.',
            f"Documented intent: {help_text or '(no cached help)'}",
            locator,
        ))
    return lines


def files(root):
    """Return selected legacy documentation, mod sources and the CVar cache by logical path.

    Use a separate mod root, skip unsupported, archive, build, vendor, private and
    hidden inputs and omit bundled docs identical to canonical copies. This optional
    corpus discovery is not used by the engineering profile and does not restore
    unavailable local resources.
    """
    mods = mod_root(root)
    found = {}
    allowed_suffixes = knowledge.TEXT_SUFFIXES - {'.log', '.tsv'}
    folders = [
        'reference/ue4ss/docs',
        'projects/FSRControlPanel',
        'projects/FSRPanelOverlay',
        'research',
        'profiles/graphics',
        'benchmarks/reports',
        'reference/ue4ss/distributions/dev-4.0.0',
        'reference/ue4ss/dev-runtime.md',
        'reference/ue4ss/agent-guide',
    ]
    for folder in folders:
        owner = mods if is_mod_path(folder) else root
        base = workspace_path(root, folder)
        if not base.exists():
            continue
        if base.is_file():
            candidates = [base]
        else:
            candidates = []
            for directory, dirs, names in os.walk(base):
                parent = Path(directory)
                dirs[:] = sorted(
                    name for name in dirs
                    if not name.startswith('.') and name not in SKIP_DIRECTORIES
                )
                for name in sorted(names):
                    if not name.startswith('.'):
                        candidates.append(parent / name)
        for p in candidates:
            relative = p.relative_to(owner)
            if (not p.is_file()
                    or any(part.startswith('.') or part in SKIP_DIRECTORIES for part in relative.parts)
                    or p.suffix.lower() not in allowed_suffixes):
                continue
            path = workspace_path(root, relative.as_posix())
            if 'Docs' in relative.parts:
                canonical = workspace_path(root, 'reference/ue4ss/docs/' +
                                           Path(*relative.parts[relative.parts.index('Docs') + 1:]).as_posix())
                if canonical.is_file() and canonical.read_bytes() == p.read_bytes():
                    continue  # Index duplicates once; include future changed/new bundled docs.
            found[relative.as_posix()] = path
    found[CVAR_CACHE] = workspace_path(root, CVAR_CACHE)
    return found



def add_commands(sp):
    """Register optional CVar, subsystem and metadata CLI commands and their bounded argument choices."""
    from .context_subsystem import ROLES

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
    q=sp.add_parser('cvar'); q.add_argument('name')
    q=sp.add_parser('subsystem'); q.add_argument('query'); q.add_argument('--group',default='')
    q.add_argument('--role',choices=ROLES); q.add_argument('--limit',type=int,default=5)
    q.add_argument('--offset',type=int,default=0)


def objective_concepts(terms):
    # Require combinations of independent concepts before routing a paraphrase.
    # A shared noun or the verb "reduce" is insufficient.
    """Return scoped capability matches, a CVar selector or an ambiguity message.

    Use explicit combinations of supplied token/phrase terms for known objectives.
    Do not infer general semantics; multiple detected intents require clarification.
    """
    def has(*aliases):
        """Return whether the supplied objective terms contain any exact alias phrase."""
        return not terms.isdisjoint(aliases)

    foliage = has("foliage", "vegetation", "plant", "plants", "bush", "bushes", "shrub",
                  "shrubs", "leaf", "leaves", "grass", "undergrowth", "trees", "bracken")
    audio = has("audio", "sound", "sounds", "audible", "acoustic", "volume", "noise", "noisy",
                "rustle", "rustling", "crackle", "crackling", "quiet", "quieter", "wwise", "rtpc")
    distance = has("draw distance", "cull distance", "render distance", "view distance") or (
        has("draw", "draws", "drawing", "render", "renders", "appear", "appears", "pop in")
        and has("farther", "further", "closer"))
    density = has("density", "thin out", "sparse", "sparser", "fewer", "less dense", "less vegetation")
    visual = distance or has("rendered", "rendering", "visible", "visual", "on screen",
                             "shadows", "shadow", "drawn", "density")

    adjust = has("adjust", "change", "tune", "reduce", "increase", "lower", "turn down", "turn up", "control")
    if foliage and (audio and visual or adjust and not (audio or visual)):
        return [], None, "No curated match. Foliage intent is ambiguous. Specify sound or rendering."

    cvars = has("cvar", "cvars", "console variable", "console variables")
    console_controls = has("console") and has("knob", "knobs", "setting", "settings", "variable", "variables")
    enumerate_intent = has("enumerate", "list", "inventory", "catalog", "dump", "which", "show", "collect",
                           "see all", "what are")
    runtime = has("live", "runtime", "run time", "registered", "in game", "running", "currently")
    enclosed = has("room", "rooms", "indoor", "indoors", "inside", "interior", "cave", "caves",
                   "tunnel", "tunnels", "hallway", "hallways", "corridor", "corridors", "bunker")
    echo = has("echo", "echoes", "echoey", "echoing", "reverb", "reverberation", "reverberant")
    speech = has("voices", "voice", "speech", "dialogue")
    class_lookup = (
        has("class", "uclass") and has("loaded", "in memory", "resident")
        and has("path", "full name", "qualified name", "object name", "object address")
        and not has("unloaded", "not loaded", "not already", "isn t loaded", "unload", "reload",
                    "load an asset", "load a class", "load from disk")
    )
    fog = has("fog", "mist") and has("volumetric", "3d", "voxel", "voxels", "froxel", "froxels")
    routes = [
        (foliage and audio, "capability:environmental-foliage-volume", "vegetation and sound"),
        (enumerate_intent and (cvars or console_controls and runtime),
         "capability:cvar-enumeration", "listing console variables or live console settings"),
        (enclosed and (echo or (audio or speech) and
                       has("bounce", "bounces", "bouncing", "linger", "lingering", "reflections", "reflected")),
         "question:indoor-reverberation", "enclosed space and acoustic reflections"),
        (has("muffle", "muffled", "muffling", "muted", "occluded") and (audio or speech)
         and has("door", "doors", "wall", "walls", "barrier", "obstacle"),
         "question:acoustic-occlusion", "sound attenuation through a barrier"),
        (class_lookup, "capability:loaded-class-by-path", "resident class and object address"),
        (has("shader", "shaders", "pso") and has("compilation", "compile", "compiled", "compiling", "pipeline")
         and has("stutter", "stutters", "stuttering", "hitch", "hitches", "hitching", "spikes"),
         "capability:shader-pipeline-cache", "shader compilation and frame hitches"),
        (fog and has("quality", "grid", "depth", "resolution", "slices", "detail"),
         "capability:volumetric-fog-quality", "volumetric fog and grid quality"),
    ]
    matches = [(3, key, f"concepts ({reason})", "") for applies, key, reason in routes if applies]

    references = []
    if foliage and visual:
        subject = "grass" if has("grass") else "foliage"
        if density:
            references.append((f'"{subject} densityscale"', "vegetation density"))
        if distance:
            references.append((f'"{subject} culldistancescale"', "vegetation draw distance"))
    if has("streaming", "streamed", "stream") and has("texture", "textures") and has("memory", "vram", "pool"):
        references.append(("streaming AND poolsize", "texture streaming memory"))
    if has("contact shadow", "contact shadows"):
        references.append(("contactshadows", "contact shadows"))
    if has("frame generation", "frame interpolation", "dlssg", "dlss fg"):
        references.append(("(dlssg OR fi OR framegeneration) AND (enable OR enabled)", "frame generation"))
    if len(matches) + len(references) > 1:
        return matches, None, "No curated match. Multiple objectives detected. Specify one subsystem or setting."
    return matches, references[0] if references else None, None


def candidate_references(root, db, check, selector):
    """Return bounded candidate CVar reference blocks from a verified FTS generation.

    Charge manifest reads to the supplied SourceCheck budget and verify selected
    original sources before exposing historical cache excerpts. Return notices
    for unverifiable generations or absent hits; live behavior remains unknown.
    """
    features.require_switch(root, 'cvar_lookup')
    features.require_switch(root, 'lexical_search')
    try:
        result = read_text(root / "context/sources.json", check.remaining)
    except OSError:
        result = None
    if result is not None:
        check.remaining -= len(result[0])
    marker = db.execute("SELECT manifest_sha256 FROM snapshot").fetchone()
    if not result or not result[1] or marker != (digest(result[0]),):
        return [["Reference snapshot could not be verified. " + REBUILD]]
    sources = {entry["path"]: entry["sha256"] for entry in json.loads(result[0])["inputs"]}
    title_query, reason = selector
    hits = db.execute(
        "SELECT title, path, line, substr(body, 1, 161) FROM search "
        "WHERE search MATCH ? AND kind = 'cvar' ORDER BY bm25(search), title, path, CAST(line AS INTEGER) LIMIT 2",
        (f"title : ({title_query})",),
    ).fetchall()
    if not hits:
        return [["No indexed candidate reference for the detected objective."]]

    notices, references = {}, []
    for title, path, line, help_text in hits:
        state = check.status(path, sources.get(path))
        if state != "verified":
            notices[path] = [f"Reference source {state} [{path}]. {REBUILD}"]
            continue
        help_text = " ".join(help_text.split())
        if len(help_text) > 160:
            help_text = help_text[:160].rstrip() + "…"
        references.append([
            f"Candidate reference [cvar] {title} ({reason}).",
            f"{path}:{line}",
            "Historical cache. Live value, access flags and target-build behavior are unverified.",
            *([f"Cached help: {help_text}"] if help_text else []),
        ])
    return [*notices.values(), *references]


