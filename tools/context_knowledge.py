"""Validate and query the knowledge catalog within the context snapshot."""

import hashlib
import json
import os
import re
from pathlib import Path

from context_paths import workspace_path

DIRECTORY = Path("context/knowledge")
TAXONOMY = (DIRECTORY / "taxonomy.json").as_posix()
READ_LIMIT = 2 * 1024 * 1024
OUTPUT_LIMIT = 2500
MIN_PACKET = 256
MAX_PACKET = 16384
COVERAGE = "Catalog coverage unchecked. Run check to verify all inputs."
REBUILD = "Run check, review the inputs, then rebuild."
TEXT_SUFFIXES = {".md", ".txt", ".log", ".lua", ".c", ".py", ".js", ".sh", ".ini", ".cfg", ".json", ".tsv"}
HISTORY_TYPES = ("evidence", "experiment", "finding", "question")
FINDING_OUTCOMES = {
    "runtime_observed": "positive",
    "experimentally_validated": "positive",
    "contradicted_under_conditions": "negative",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inputs(root):
    return sorted((root / DIRECTORY).rglob("*.json"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict), f"expected fields {', '.join(required)}; value is not an object")
    missing = sorted(set(required) - value.keys())
    extra = sorted(value.keys() - set(required) - set(optional))
    require(not missing and not extra,
            f"expected fields {', '.join(required)}; missing: {', '.join(missing) or 'none'}; "
            f"unexpected: {', '.join(extra) or 'none'}")


def string(value):
    require(isinstance(value, str) and value.strip() and value.isprintable(), "expected printable text")


def slug(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value),
            "invalid identifier")


def sequence(value, validate, *, nonempty=True):
    require(isinstance(value, list) and (value or not nonempty), "expected a list")
    for item in value:
        validate(item)


def record_type(identifier):
    return identifier.partition(":")[0]


def research_scope(record):
    return tuple(record[key] for key in ("claim", "scope", "target", "build"))


def supersession_link(link):
    fields(link, ("id", "reason"))
    string(link["id"])
    string(link["reason"])


def validate_research(record, kind, common, resolve):
    optional = ("aliases", "supersedes")
    if kind == "question":
        fields(record, (*common, "next_check", "routes"), optional)
        string(record["next_check"])
        sequence(record["routes"], lambda ref: resolve(ref, pinned=False))
        return

    required = (*common, "claim", "target", "build")
    if kind == "experiment":
        fields(record, (*required, "procedure", "conditions", "result", "outcome", "originals"),
               (*optional, "controls", "restoration"))
        for key in ("procedure", "conditions"):
            sequence(record[key], string)
        string(record["result"])
        require(record["outcome"] in ("positive", "negative", "inconclusive"), "invalid experiment outcome")
        sequence(record.get("controls", []), string, nonempty=record["outcome"] == "negative")
        if "restoration" in record:
            string(record["restoration"])
        sequence(record["originals"], lambda ref: resolve(ref, pinned=True))
    else:
        fields(record, (*required, "validation", "evidence"), optional)
        require(isinstance(record["validation"], str)
                and record["validation"] in ("supported", *FINDING_OUTCOMES), "invalid finding validation")
        sequence(record["evidence"], string)
        require(len(set(record["evidence"])) == len(record["evidence"]), "duplicate finding evidence")
    string(record["claim"])
    for key in ("target", "build"):
        if record[key] is not None:
            string(record[key])


def validate_research_links(records):
    superseded = {}
    for identifier, record in records.items():
        for link in record.get("supersedes", []):
            previous = link["id"]
            require(previous in records and record_type(previous) in HISTORY_TYPES,
                    f"{identifier}: dangling supersession {previous}")
            require(previous not in superseded, f"{previous}: multiple superseding records")
            superseded[previous] = identifier
        if record_type(identifier) != "finding":
            continue
        for key in record["evidence"]:
            require(key in records and record_type(key) in ("experiment", "evidence"),
                    f"{identifier}: dangling or invalid evidence {key}")
            evidence = records[key]
            if record_type(key) == "experiment":
                expected = FINDING_OUTCOMES.get(record["validation"], "positive")
                valid = (research_scope(record) == research_scope(evidence)
                         and evidence["outcome"] == expected)
            else:
                valid = (record["validation"] == "supported" and evidence["mode"] == "static"
                         and record["claim"] == evidence["summary"] and record["scope"] == evidence["scope"]
                         and record["target"] is None and record["build"] is None)
            require(valid, f"{identifier}: invalid promotion from {key}; claim, scope and outcome must support it")
    visited = set()
    for identifier in superseded:
        chain = set()
        current = identifier
        while current in superseded and current not in visited:
            require(current not in chain, f"{identifier}: supersession cycle")
            chain.add(current)
            current = superseded[current]
        visited.update(chain)


def load_json(root, rel):
    raw = workspace_path(root, rel).read_bytes()
    data = json.loads(raw.decode("utf-8"))
    require(isinstance(data, dict) and type(data.get("schema_version")) is int
            and data["schema_version"] == 1, "expected schema_version 1")
    return data, digest(raw), len(raw)


def anchor_line(raw, anchor):
    content = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    first = content.find(anchor)
    if first >= 0 and content.find(anchor, first + 1) < 0:
        return content.count("\n", 0, first) + 1
    return None


def read_text(path, limit):
    if not path.is_file():
        raise FileNotFoundError(path)
    with path.open("rb") as file:
        size = os.fstat(file.fileno()).st_size
        if size > limit:
            return None
        raw = file.read(size)
        if len(raw) != size or os.fstat(file.fileno()).st_size != size:
            # Count bytes read even when the file changed during the read.
            return raw, False
    return raw, True


def inspect_reference(root, ref, *, pinned, strict=False, cache=None):
    """Apply the catalog's source-reference contract; strict mode is for authoring."""
    fields(ref, ("path", "anchor", "sha256") if pinned else ("path", "anchor"))
    string(ref["anchor"])
    path = workspace_path(root, ref["path"])
    require(path.suffix.lower() in TEXT_SUFFIXES, "expected a cited text source")
    if cache is None:
        cache = {}
    if path not in cache:
        result = read_text(path, READ_LIMIT)
        require(result is not None, f"cited text exceeds {READ_LIMIT} bytes: {ref['path']}")
        raw, complete = result
        require(complete, f"cited text changed during read: {ref['path']}")
        cache[path] = raw, digest(raw)
    raw, sha = cache[path]
    if pinned:
        require(isinstance(ref["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]),
                f"invalid pinned sha256: {ref['path']}")
    line = anchor_line(raw, ref["anchor"])
    if line is None and (strict or not pinned or ref["sha256"] == sha):
        content = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        count = content.count(ref["anchor"])
        if strict:
            raise ValueError(f"{'missing' if count == 0 else 'ambiguous'} anchor in {ref['path']} ({count} matches)")
        raise ValueError(f"missing or ambiguous anchor in {ref['path']}")
    if strict and pinned and ref["sha256"] != sha:
        raise ValueError(f"stale sha256 in {ref['path']}: pinned {ref['sha256']}, current {sha}; review before repinning")
    return sha, len(raw), line


def build_catalog(root, db, indexed_sources, *, record_paths=None):
    """Return fingerprint inputs. Catalog content stays outside legacy FTS."""
    db.execute("CREATE TABLE knowledge(id TEXT PRIMARY KEY, path TEXT, sha256 TEXT, body TEXT)")
    sources = {}
    references = {}
    records = {}

    def index_source(path, sha, size, role):
        sources[path] = {"path": path, "sha256": sha, "bytes": size, "role": role}

    def resolve(ref, *, pinned):
        sha, size, line = inspect_reference(root, ref, pinned=pinned, cache=references)
        index_source(ref["path"], sha, size, "citation")
        ref.update(build_sha256=sha, line=line)

    taxonomy, sha, size = load_json(root, TAXONOMY)
    fields(taxonomy, ("schema_version", "domains", "mechanisms"))
    index_source(TAXONOMY, sha, size, "catalog")
    db.execute("INSERT INTO knowledge VALUES (?,?,?,?)",
               ("taxonomy", TAXONOMY, sha, json.dumps(taxonomy)))

    def facet(value):
        fields(value, ("id", "label"))
        slug(value["id"])
        string(value["label"])

    facets = {}
    for key in ("domains", "mechanisms"):
        sequence(taxonomy[key], facet)
        facets[key] = {item["id"] for item in taxonomy[key]}
        require(len(facets[key]) == len(taxonomy[key]), f"duplicate {key} ID")

    for path in (record_paths if record_paths is not None else inputs(root)):
        rel = path.relative_to(root).as_posix()
        if rel == TAXONOMY:
            continue
        try:
            record, sha, size = load_json(root, rel)
            identifier = record.get("id")
            string(identifier)
            kind, _, name = identifier.partition(":")
            slug(name)
            require(identifier not in records, f"duplicate ID {identifier}")
            common = ("schema_version", "id", "title", "summary", "scope")
            if kind == "capability":
                fields(record, (*common, "domains", "mechanisms", "aliases", "validation", "evidence"),
                       ("implementation", "cvars"))
                for key, known in facets.items():
                    sequence(record[key], slug)
                    require(set(record[key]) <= known and len(set(record[key])) == len(record[key]),
                            f"unknown or duplicate {key} facet")
                sequence(record["aliases"], string)
                require(record["validation"] in ("hypothetical", "static_observed"),
                        "invalid capability validation")

                def link(item):
                    fields(item, ("id", "role"))
                    string(item["id"])
                    require(item["role"] in ("support", "contradiction", "context"), "invalid evidence role")

                sequence(record["evidence"], link)
                require(len({item["id"] for item in record["evidence"]}) == len(record["evidence"]),
                        "duplicate evidence link")
                sequence(record.get("implementation", []), lambda ref: resolve(ref, pinned=False), nonempty=False)
                if "cvars" in record:
                    sequence(record["cvars"], string)
                    require(len(set(record["cvars"])) == len(record["cvars"]), "duplicate exact CVar name")
                    record["cvar_sources"] = {}
                    for name in record["cvars"]:
                        row = db.execute("SELECT path FROM cvars WHERE name = ?", (name,)).fetchone()
                        require(row is not None, f"unknown exact CVar name {name}")
                        path = row[0]
                        record["cvar_sources"][path] = indexed_sources[path]["sha256"]
            elif kind == "evidence":
                fields(record, (*common, "kind", "mode", "sources"), ("aliases", "artifact", "supersedes"))
                require(record["kind"] == "observation" and record["mode"] in ("static", "reported"),
                        "invalid evidence kind or mode")
                sequence(record["sources"], lambda ref: resolve(ref, pinned=True))
                if "artifact" in record:
                    string(record["artifact"])
            else:
                require(kind in HISTORY_TYPES, "unknown record type")
                validate_research(record, kind, common, resolve)
            if kind in HISTORY_TYPES:
                sequence(record.get("aliases", []), string, nonempty=False)
                if "supersedes" in record:
                    sequence(record["supersedes"], supersession_link)
            for key in ("title", "summary", "scope"):
                string(record[key])
            records[identifier] = record
            index_source(rel, sha, size, "catalog")
            db.execute("INSERT INTO knowledge VALUES (?,?,?,?)", (identifier, rel, sha, json.dumps(record)))
        except (OSError, ValueError) as error:
            raise ValueError(f"{rel}: {error}") from error

    for identifier, record in records.items():
        if identifier.startswith("capability:"):
            static_support = False
            for link in record["evidence"]:
                evidence = records.get(link["id"])
                require(evidence is not None and link["id"].startswith("evidence:"),
                        f"{identifier}: dangling evidence {link['id']}")
                if link["role"] == "support":
                    require(evidence["mode"] == "static", f"{identifier}: reported evidence cannot support the claim")
                    static_support = True
            require(record["validation"] != "static_observed" or static_support,
                    f"{identifier}: static_observed requires directly supporting static evidence")
    validate_research_links(records)
    return sources


class SourceCheck:
    def __init__(self, root):
        self.root = root
        self.remaining = READ_LIMIT
        self.seen = {}
        self.locators = set()

    def status(self, path, expected):
        if path not in self.seen:
            try:
                result = read_text(workspace_path(self.root, path), self.remaining)
            except FileNotFoundError:
                self.seen[path] = ("missing", None)
            except (OSError, ValueError):
                self.seen[path] = ("unverified", None)
            else:
                if result is None:
                    self.seen[path] = ("unverified", None)
                else:
                    raw, complete = result
                    self.remaining -= len(raw)
                    self.seen[path] = ("verified", digest(raw)) if complete else ("unverified", None)
        status, actual = self.seen[path]
        if status == "verified" and actual != expected:
            return "changed"
        return status

    def locator(self, ref, *, problems_only=False):
        locator = self.source_status(ref, problems_only=problems_only)
        if locator is not None:
            self.locators.add(locator)
        return locator

    def source_status(self, ref, *, problems_only):
        path = ref["path"]
        state = self.status(path, ref["build_sha256"])
        if state != "verified":
            return f"Source {state} [{path}]. {REBUILD}"
        if ref["line"] is None:
            return f"Source anchor unresolved [{path}]. Pinned claim requires review."
        locator = f"{path}:{ref['line']} ({ref['anchor']})"
        if ref.get("sha256", ref["build_sha256"]) != ref["build_sha256"]:
            return f"Source revision changed. Pinned claim requires review. Navigation only: {locator}"
        return None if problems_only else locator


def words(value):
    return re.findall(r"[^\W_]+", value.casefold())


def objective_terms(target):
    tokens = words(target)
    return {" ".join(tokens[start:start + size])
            for size in (1, 2, 3) for start in range(len(tokens) - size + 1)}


def objective_concepts(terms):
    # Require combinations of independent concepts before routing a paraphrase.
    # A shared noun or the verb "reduce" is insufficient.
    def has(*aliases):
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
    """Probe scoped CVar titles in the existing FTS generation."""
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


def match(query, record):
    if query.strip().casefold() == record["id"]:
        return 0, "exact ID"
    query_words = words(query)
    query_phrase = " " + " ".join(query_words) + " "
    phrases = (*record.get("aliases", []), record["title"])
    for alias in phrases:
        terms = words(alias)
        if len(terms) >= 2 and " " + " ".join(terms) + " " in query_phrase:
            return 1, f'phrase "{alias}"'
    for alias in phrases:
        terms = words(alias)
        for first, second in zip(terms, terms[1:]):
            if len(first) >= 4 and len(second) >= 4 and f" {first} {second} " in query_phrase:
                return 2, f'terms "{first} {second}"'
    return None


def candidates(target, rows):
    matches = []
    for key, (_, _, item) in rows.items():
        if key == "taxonomy":
            continue
        choices = []
        direct = match(target, item)
        if direct:
            choices.append((*direct, ""))
        if record_type(key) == "capability":
            for link in item["evidence"]:
                evidence = rows[link["id"]][2]
                linked = match(target, evidence)
                if linked and ("aliases" in evidence or linked[0] == 0):
                    choices.append((*linked, evidence["id"]))
        if choices:
            rank, reason, source = min(choices, key=lambda choice: (choice[0], bool(choice[2]), choice[2]))
            matches.append((rank, key, reason, source))
    return sorted(matches)


def capped_output(blocks):
    lines = [COVERAGE]
    size = len((COVERAGE + "\n").encode("utf-8"))
    notice = "Some entries omitted to fit the 2,500-byte limit."
    space = OUTPUT_LIMIT - len((notice + "\n").encode("utf-8"))
    omitted = False
    for block in blocks:
        length = len((block + "\n").encode("utf-8"))
        if size + length <= space:
            lines.append(block)
            size += length
        else:
            omitted = True
    if omitted:
        lines.append(notice)
    return "\n".join(lines)


def packet_output(blocks, budget, excluded, locators):
    """Fit complete entries, reserving space for notices and final newlines."""
    def notices(omitted):
        return f"Excluded IDs: {len(excluded)}. Entries omitted for budget: {omitted}."

    def size(line):
        return len((line + "\n").encode("utf-8"))

    space = budget - size(COVERAGE) - size(notices(len(blocks)))
    lines = [COVERAGE]
    included = 0
    seen_locators = set()
    for block in blocks:
        entry = [line for line in block if line not in seen_locators]
        length = sum(map(size, entry))
        if length <= space:
            lines.extend(entry)
            included += 1
            space -= length
            seen_locators.update(locators.intersection(entry))
    lines.append(notices(len(blocks) - included))
    return "\n".join(lines)


def query(root, db, command, target, limit, *, budget=OUTPUT_LIMIT, exclude=(), target_build=None):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'knowledge'").fetchone():
        raise ValueError("Build the context index to enable catalog retrieval.")
    rows = {key: (path, sha, json.loads(body))
            for key, path, sha, body in db.execute("SELECT * FROM knowledge ORDER BY id")}
    check = SourceCheck(root)
    excluded = set()
    exclusion = (re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, sorted(set(exclude)))) + r")(?![\w-])",
                            re.IGNORECASE) if exclude else None)
    exclude = set(exclude)
    superseded = {link["id"]: (key, link["reason"]) for key, (_, _, item) in rows.items()
                  for link in item.get("supersedes", [])}

    def record_status(key):
        path, sha, _ = rows[key]
        state = check.status(path, sha)
        return None if state == "verified" else f"{key}: Catalog input {state} [{path}]. {REBUILD}"

    def allowed(key):
        if key in exclude:
            excluded.add(key)
            return False
        return True

    def related(item):
        kind = record_type(item["id"])
        if kind == "capability":
            return [link["id"] for link in item["evidence"]]
        if kind == "finding":
            return item["evidence"]
        return []

    def history_status(key):
        if key not in superseded:
            return None
        successor, reason = superseded[key]
        stale = record_status(successor)
        if not allowed(successor):
            return "Historical supersession requires review." if stale else "Historical record (superseded)."
        if stale:
            return f"Historical supersession requires review. {stale}"
        return f"Historical record superseded by {successor}. Reason: {reason}"

    def evidence_details(key):
        stale = record_status(key)
        if stale:
            return [stale]
        item = rows[key][2]
        problems = source_problems(item)
        status = f"{item['mode']}, historical source requires review" if problems else item["mode"]
        details = [f"{key} ({status}) — {item['title']}", item["summary"], item["scope"]]
        if historical := history_status(key):
            details.insert(1, historical)
        if "artifact" in item:
            details.append(item["artifact"])
        details.extend(check.locator(ref) for ref in item["sources"])
        return details

    def source_problems(item):
        refs = item.get("sources", item.get("originals", []))
        return [problem for ref in refs if (problem := check.locator(ref, problems_only=True))]

    def current_evidence(key):
        return key not in superseded and not record_status(key) and not source_problems(rows[key][2])

    def conflict_details(item):
        kind = record_type(item["id"])
        if kind == "experiment":
            outcome = item["outcome"]
            supporting_runs = [item["id"]]
        else:
            outcome = FINDING_OUTCOMES.get(item["validation"], "positive")
            supporting_runs = [key for key in item["evidence"] if record_type(key) == "experiment"]
        if outcome == "inconclusive":
            return []
        conditions = {frozenset(rows[key][2]["conditions"]) for key in supporting_runs if current_evidence(key)}
        if not conditions:
            return []
        conflicts = [key for key, (_, _, other) in rows.items()
                     if record_type(key) == "experiment" and research_scope(other) == research_scope(item)
                     and other["outcome"] not in (outcome, "inconclusive")
                     and frozenset(other["conditions"]) in conditions and current_evidence(key)]
        if not conflicts:
            return []
        label = ("Conflicting evidence at the recorded scope" if item["target"] and item["build"]
                 else "Opposing recorded outcomes with unknown target or build comparability")
        visible = [key for key in conflicts if allowed(key)]
        return [f"{label}: {', '.join(visible)}." if visible else f"{label}."]

    def build_details(item):
        build = item["build"]
        status = f"Target: {item['target'] or 'unknown'}. Recorded build: {build or 'unknown'}."
        if target_build is not None:
            if build is None:
                status += " Target-build applicability unknown."
            elif build == target_build:
                status += " Target build matches literally."
            else:
                status += " Target build mismatch."
        return status

    def research_details(key, *, full):
        stale = record_status(key)
        if stale:
            return [stale]
        item = rows[key][2]
        kind = record_type(key)
        if kind == "evidence":
            return evidence_details(key)
        historical = history_status(key)
        conflicts = conflict_details(item) if not historical and kind != "question" else []
        status = "open question"
        if kind == "experiment":
            status = f"{item['outcome']} experiment"
            if source_problems(item):
                status += ", original results require review"
        elif kind == "finding":
            validation = item["validation"]
            if historical or any(not current_evidence(link) for link in item["evidence"]):
                status = f"historical finding, recorded as {validation}; support requires review"
            elif conflicts:
                status = f"conflicting findings, recorded as {validation}"
            else:
                status = validation
        lines = [f"{key} [{status}] — {item['title']}", item["summary"], item["scope"]]
        if historical:
            lines.insert(1, historical)
        if kind == "question":
            if full:
                lines.append(f"Next check: {item['next_check']}")
                lines.extend(check.locator(ref) for ref in item["routes"])
            return lines
        lines.extend((build_details(item), f"Claim tested: {item['claim']}"))
        lines.extend(conflicts)
        if kind == "experiment":
            lines.append(f"Observed result: {item['result']}")
            lines.append(f"Conditions: {' | '.join(item['conditions'])}")
            if full:
                for key, label in (("procedure", "Procedure"), ("controls", "Controls")):
                    if item.get(key):
                        lines.append(f"{label}: {' | '.join(item[key])}")
                if "restoration" in item:
                    lines.append(f"Restoration: {item['restoration']}")
            lines.extend(check.locator(ref) for ref in item["originals"])
        elif full:
            for link in item["evidence"]:
                lines.append(f"Support: {link}")
                if stale := record_status(link):
                    lines.append(stale)
                else:
                    lines.extend(source_problems(rows[link][2]))
                if historical_support := history_status(link):
                    lines.append(historical_support)
        return lines

    def capability_details(item, *, full):
        key = item["id"]
        stale = record_status(key)
        if stale:
            return [stale]
        labels = rows["taxonomy"][2]
        facets = [
            ", ".join(entry["label"] for entry in labels[facet] if entry["id"] in item[facet])
            for facet in ("domains", "mechanisms")
        ]
        stale_support = any(
            not current_evidence(link["id"])
            for link in item["evidence"] if link["role"] == "support"
        )
        status = item["validation"] + (", historical source requires review" if stale_support else "")
        lines = [f"{key} — {item['title']} [{status}]",
                 f"{facets[0]} / {facets[1]}", item["summary"], item["scope"]]
        lines.extend(cvar_details(item))
        for link in item["evidence"]:
            evidence_id = link["id"]
            evidence = rows[evidence_id][2]
            if full or record_status(evidence_id):
                lines.append(f"{link['role']}:")
                lines.extend(evidence_details(evidence_id))
            else:
                lines.append(f"{link['role']}: {evidence_id} ({evidence['mode']})")
                if historical := history_status(evidence_id):
                    lines.append(historical)
                if link["role"] == "support":
                    lines.extend(check.locator(ref) for ref in evidence["sources"])
                else:
                    lines.extend(source_problems(evidence))
        lines.extend(check.locator(ref) for ref in item.get("implementation", []))
        return lines

    def cvar_details(item):
        lines = []
        for name in item.get("cvars", []):
            origin, value, help_text, path, line = db.execute(
                "SELECT origin, value, help, path, line FROM cvars WHERE name = ?", (name,)
            ).fetchone()
            state = check.status(path, item["cvar_sources"][path])
            if state != "verified":
                lines.append(f"CVar source {state} [{path}]. {REBUILD}")
                continue
            locator = f"{path}:{line}"
            check.locators.add(locator)
            lines.extend((
                f"CVar mapping rule: exact name {name} (curated by {item['id']}).",
                f"Cache snapshot: {value or '(empty)'}. Origin marker: {origin or '(empty)'}. "
                "Live value and engine access flags are unverified.",
                f"Documented intent: {help_text or '(no cached help)'}",
                locator,
            ))
        return lines

    def packet(blocks):
        visible = []
        for lines in blocks:
            block = "\n".join(lines)
            hidden = set(exclusion.findall(block)) if exclusion else set()
            if hidden:
                excluded.update(key.casefold() for key in hidden)
            else:
                visible.append(lines)
        return packet_output(visible, budget, excluded, check.locators)

    def primary_details(key):
        item = rows[key][2]
        kind = record_type(key)
        if kind == "capability":
            support = [link["id"] for link in item["evidence"] if link["role"] == "support"]
            status = item["validation"]
            if any(not current_evidence(link) for link in support):
                status += ", historical source requires review"
            lines = [f"{key} [{status}] — {item['title']}", item["summary"], item["scope"]]
        else:
            lines = research_details(key, full=False)
            support = related(item)
        if kind == "question":
            lines.append(check.locator(item["routes"][0]))
        for link in support:
            if allowed(link):
                evidence = rows[link][2]
                if stale := record_status(link):
                    lines.append(stale)
                else:
                    refs = evidence.get("sources", evidence.get("originals", []))
                    lines.append(check.locator(refs[0]))
                break
        return lines

    def next_steps(key):
        item = rows[key][2]
        if record_type(key) == "question":
            return [f"Next check for {key}: {item['next_check']}",
                    *(check.locator(ref) for ref in item["routes"][1:])]
        lines = cvar_details(item)
        if item.get("implementation"):
            lines.extend([f"Source follow-up for {key}", *(check.locator(ref) for ref in item["implementation"])])
        return lines

    def history_and_packets(matches, no_match):
        direct = {}
        linked = {}
        stale_matches = {}
        for _, key, _, source in matches:
            stale = record_status(key)
            if stale:
                stale_matches[key] = stale
            if not source:
                direct.setdefault(key, None)
                if not stale:
                    for link in related(rows[key][2]):
                        linked.setdefault(link, None)
            elif not stale:
                direct.setdefault(source, None)

        if command == "history":
            keys = [key for key in dict.fromkeys((*direct, *linked)) if record_type(key) in HISTORY_TYPES]
            blocks = [line for key in keys[:limit] for line in research_details(key, full=True)]
            blocks.extend(stale for key, stale in stale_matches.items() if key not in keys)
            return capped_output(blocks or ["No curated history. Try a specific research phrase or record ID."])

        answers, evidence, followups = [], [], []
        for key in direct:
            if not allowed(key):
                continue
            if stale := record_status(key):
                answers.append([stale])
                continue
            answers.append(primary_details(key))
            followups.append(key)
        answers.extend([stale] for key, stale in stale_matches.items() if key not in direct and allowed(key))
        for key in linked:
            if key not in direct and allowed(key):
                evidence.append(research_details(key, full=False))
        steps = [follow_up for key in followups if (follow_up := next_steps(key))]
        blocks = [*answers, *evidence, *steps]
        if not blocks:
            blocks = [["No packet entries after exclusions." if excluded else no_match]]
        return packet(blocks)

    stale = record_status("taxonomy")
    if stale:
        return packet([[stale]]) if command == "context" else capped_output([stale])
    if command == "show":
        if target == "taxonomy" or target not in rows:
            return capped_output(["Unknown record ID. Use goal to find stable catalog IDs."])
        item = rows[target][2]
        details = (capability_details(item, full=True) if target.startswith("capability:")
                   else research_details(target, full=True))
        return capped_output(details)

    matches = candidates(target, rows)
    no_match = "No curated match. Try a specific task phrase, or use search for a known symbol."
    exact = matches and matches[0][0] == 0
    if command != "history" and not exact:
        concepts, selector, ambiguity = objective_concepts(objective_terms(target))
        if ambiguity:
            return packet([[ambiguity]]) if command == "context" else capped_output([ambiguity])
        if not matches:
            matches = [entry for entry in concepts if entry[1] in rows]
            if not matches and selector and command == "context":
                return packet([["No curated match."], *candidate_references(root, db, check, selector)])
            from context_subsystem import identify
            subsystem_key = identify(target) if command in ("goal", "context") else None
            if not matches and subsystem_key and re.search(
                    r"\b(performance|quality|settings?|controls?|cvars?|tuning|tune|memory|resource|resources)\b",
                    target, re.I):
                line = f"No curated match. Explore CVar subsystem: subsystem {subsystem_key} (grouped cache overview)."
                return packet([[line]]) if command == "context" else capped_output([line])
            if not matches and command in ("goal", "context"):
                from context_research_routes import metadata_leads
                lead = metadata_leads(root, target, limit=limit if command == "goal" else 5)
                if lead:
                    if command == "goal":
                        return capped_output([lead])
                    lines = []
                    for line in lead.splitlines():
                        if line.casefold() in exclude:
                            excluded.add(line.casefold())
                        else:
                            lines.append(line)
                    if not any(line.startswith(("class:", "function:", "struct:", "enum:", "package:"))
                               for line in lines):
                        lines = ["No packet entries after exclusions."] if excluded else lines
                    return packet([lines])
            if not matches and command in ("goal", "context"):
                if subsystem_key:
                    line = f"No curated match. Explore CVar subsystem: subsystem {subsystem_key} (grouped cache overview)."
                    return packet([[line]]) if command == "context" else capped_output([line])
    if command in ("history", "context"):
        return history_and_packets(matches, no_match)
    if not matches:
        return capped_output([no_match])
    blocks = []
    linked_matches = {source for _, _, _, source in matches if source}
    goal_matches = [entry for entry in matches if entry[1] not in linked_matches]
    seen = set()
    for _, key, reason, source in goal_matches:
        if (source or key) in seen:
            continue
        seen.add(source or key)
        stale = record_status(key) or (record_status(source) if source else None)
        if stale:
            blocks.append(stale)
        elif source:
            route = f"{key} → {source} (match: {reason}). Use show {source}."
            blocks.append("\n".join([route, *source_problems(rows[source][2])]))
        elif key.startswith("capability:"):
            details = capability_details(rows[key][2], full=False)
            blocks.append("\n".join([f"Match: {reason}", *details]))
        else:
            details = research_details(key, full=True)
            blocks.append("\n".join([f"Match: {reason}", *details]))
        if len(blocks) == limit:
            break
    return capped_output(blocks)
