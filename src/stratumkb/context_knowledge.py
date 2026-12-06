"""Validate and query the knowledge catalog within the context snapshot."""

import hashlib
import json
import os
import re
from pathlib import Path

from .context_paths import legacy_profile, workspace_path
from . import context_features as features

DIRECTORY = Path("context/knowledge")
TAXONOMY = (DIRECTORY / "taxonomy.json").as_posix()
READ_LIMIT = 2 * 1024 * 1024
OUTPUT_LIMIT = 2500
MIN_PACKET = 256
MAX_PACKET = 16384
COVERAGE = "This query skips the full input scan. stratum check verifies index membership and hashes."
REBUILD = "Run check, review the inputs, then rebuild."
TEXT_SUFFIXES = {".md", ".txt", ".log", ".lua", ".c", ".cc", ".cpp", ".h", ".hpp", ".py", ".js", ".sh", ".ini", ".cfg", ".json", ".tsv"}
HISTORY_TYPES = ("evidence", "experiment", "finding", "question")
FINDING_OUTCOMES = {
    "runtime_observed": "positive",
    "experimentally_validated": "positive",
    "contradicted_under_conditions": "negative",
}


def digest(raw):
    """Return the lowercase SHA-256 identity of a byte stream."""
    return hashlib.sha256(raw).hexdigest()


def inputs(root):
    """Return sorted authored JSON input paths recursively under context/knowledge/."""
    return sorted((root / DIRECTORY).rglob("*.json"))


def require(condition, message):
    """Raise ValueError with message when a validation condition is false."""
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=()):
    """Require an object with exactly the required and permitted optional field names."""
    require(isinstance(value, dict), f"expected fields {', '.join(required)}; value is not an object")
    missing = sorted(set(required) - value.keys())
    extra = sorted(value.keys() - set(required) - set(optional))
    require(not missing and not extra,
            f"expected fields {', '.join(required)}; missing: {', '.join(missing) or 'none'}; "
            f"unexpected: {', '.join(extra) or 'none'}")


def string(value):
    """Require a nonempty printable string, rejecting whitespace-only content."""
    require(isinstance(value, str) and value.strip() and value.isprintable(), "expected printable text")


def slug(value):
    """Require lowercase alphanumeric identifier segments separated by single hyphens."""
    require(isinstance(value, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value),
            "invalid identifier")


def sequence(value, validate, *, nonempty=True):
    """Require a list and validate each member; allow an empty list only when requested."""
    require(isinstance(value, list) and (value or not nonempty), "expected a list")
    for item in value:
        validate(item)


def record_type(identifier):
    """Return the type prefix before the first colon in a record identifier."""
    return identifier.partition(":")[0]


def research_scope(record):
    """Return the exact claim, scope, target and build tuple used to compare research records."""
    return tuple(record[key] for key in ("claim", "scope", "target", "build"))


def supersession_link(link):
    """Validate the exact id/reason shape and printable content of a supersession link."""
    fields(link, ("id", "reason"))
    string(link["id"])
    string(link["reason"])


def validate_research(record, kind, common, resolve):
    """Validate question, experiment or finding fields with the supplied reference resolver.

    Resolve routes unpinned and experiment originals pinned. Enforce negative-run
    controls, permitted outcomes/validation, and explicit nullable target/build.
    Raise ValueError on schema errors; cross-record promotion is checked separately.
    """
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
    """Validate finding promotion and supersession relationships across records.

    Require matching experiment scope/outcome or exactly supported static evidence;
    reject dangling links, multiple successors and supersession cycles. Validation
    checks recorded consistency, not whether experiments actually ran.
    """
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
    """Read a schema-v1 JSON object through workspace path rules; return data, byte hash and size."""
    raw = workspace_path(root, rel).read_bytes()
    data = json.loads(raw.decode("utf-8"))
    require(isinstance(data, dict) and type(data.get("schema_version")) is int
            and data["schema_version"] == 1, "expected schema_version 1")
    return data, digest(raw), len(raw)


def anchor_line(raw, anchor):
    """Return a unique literal anchor's one-based line, or None if absent or ambiguous.

    Normalize UTF-8 BOM and CR/LF variants for location only; byte hashes remain
    identities of the original unnormalized stream.
    """
    content = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    first = content.find(anchor)
    if first >= 0 and content.find(anchor, first + 1) < 0:
        return content.count("\n", 0, first) + 1
    return None


def read_text(path, limit):
    """Read a file within a byte limit, returning (bytes, stable-size flag) or None.

    Return None without reading oversized content; a size change during reading
    returns bytes with False so callers can charge their read budget. Missing
    files raise FileNotFoundError. Stable size alone does not establish identity.
    """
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
    """Validate a pinned or unpinned text reference and return current hash, size and line.

    Resolve safe workspace paths and unique literal anchors within READ_LIMIT;
    optionally reuse a caller-supplied byte cache. Strict authoring rejects stale
    pins and unresolved anchors. Non-strict historical pins may retain changed
    originals or unresolved anchors for later review. Never rewrite authored pins.
    """
    fields(ref, ("path", "anchor", "sha256") if pinned else ("path", "anchor"))
    string(ref["anchor"])
    path = workspace_path(root, ref["path"])
    require(path.suffix.lower() in TEXT_SUFFIXES,
            f"unsupported citation suffix '{path.suffix.lower() or '(none)'}' for {ref['path']} "
            f"(expected one of {', '.join(sorted(TEXT_SUFFIXES))})")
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
    """Validate authored records and populate the caller's SQLite knowledge table.

    Return source/configuration fingerprint entries and store resolved locators
    and current hashes only in generated catalog bodies. Resolve evidence,
    supersession and optional CVar links, preserving historical pins. With no
    records engineering mode needs no taxonomy. Raise on invalid records or
    links; the caller owns transaction rollback and publication.
    """
    db.execute("CREATE TABLE knowledge(id TEXT PRIMARY KEY, path TEXT, sha256 TEXT, body TEXT)")
    sources = {}
    references = {}
    records = {}

    def index_source(path, sha, size, role):
        """Register a current input hash, byte size and role in the catalog fingerprint map."""
        sources[path] = {"path": path, "sha256": sha, "bytes": size, "role": role}

    def resolve(ref, *, pinned):
        """Inspect a reference, register its source and add generated current hash/line fields."""
        sha, size, line = inspect_reference(root, ref, pinned=pinned, cache=references)
        index_source(ref["path"], sha, size, "citation")
        ref.update(build_sha256=sha, line=line)

    paths = list(record_paths if record_paths is not None else inputs(root))
    if not paths and not legacy_profile():
        return sources
    taxonomy, sha, size = load_json(root, TAXONOMY)
    fields(taxonomy, ("schema_version", "domains", "mechanisms"))
    index_source(TAXONOMY, sha, size, "catalog")
    db.execute("INSERT INTO knowledge VALUES (?,?,?,?)",
               ("taxonomy", TAXONOMY, sha, json.dumps(taxonomy)))

    def facet(value):
        """Validate an independent taxonomy facet entry with exactly an id and label."""
        fields(value, ("id", "label"))
        slug(value["id"])
        string(value["label"])

    facets = {}
    for key in ("domains", "mechanisms"):
        sequence(taxonomy[key], facet)
        facets[key] = {item["id"] for item in taxonomy[key]}
        require(len(facets[key]) == len(taxonomy[key]), f"duplicate {key} ID")

    for path in paths:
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
                    """Validate a capability evidence link and its support, contradiction or context role."""
                    fields(item, ("id", "role"))
                    string(item["id"])
                    require(item["role"] in ("support", "contradiction", "context"), "invalid evidence role")

                sequence(record["evidence"], link)
                require(len({item["id"] for item in record["evidence"]}) == len(record["evidence"]),
                        "duplicate evidence link")
                sequence(record.get("implementation", []), lambda ref: resolve(ref, pinned=False), nonempty=False)
                if "cvars" in record:
                    require(legacy_profile(), "capability field 'cvars' requires the unreal-engine profile")
                    from .context_unreal_engine import validate_cvars
                    validate_cvars(record, db, indexed_sources)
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
    """Verify selected sources within one query's shared byte budget.

    Cache each path's current hash/status and track emitted locators for packet
    deduplication. This is selected-source verification, not whole-index coverage.
    """
    def __init__(self, root):
        """Initialize a query-local read budget, path cache and emitted-locator set for root."""
        self.root = root
        self.remaining = READ_LIMIT
        self.seen = {}
        self.buffers = {}
        self.locators = set()

    def status(self, path, expected):
        """Return verified, changed, missing or unverified relative to an expected byte hash.

        Read each safe path at most once per instance and debit actual bytes from the
        shared budget. Missing/unreadable/oversized or unstable files produce explicit
        statuses; cached hashes can be compared against different expectations.
        """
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
                    if complete:
                        self.buffers[path] = raw
                    self.seen[path] = ("verified", digest(raw)) if complete else ("unverified", None)
        status, actual = self.seen[path]
        if status == "verified" and actual != expected:
            return "changed"
        return status

    def locator(self, ref, *, problems_only=False):
        """Return a verified navigation locator or review notice and register it for deduplication."""
        locator = self.source_status(ref, problems_only=problems_only)
        if locator is not None:
            self.locators.add(locator)
        return locator

    def source_status(self, ref, *, problems_only):
        """Format source freshness, unresolved-anchor or historical-pin status for a reference.

        Return None for a verified reference only in problems_only mode. A changed
        historical pin retains navigation but explicitly requires claim review.
        """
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
    """Return case-folded Unicode alphanumeric tokens, treating underscores as separators."""
    return re.findall(r"[^\W_]+", value.casefold())


def objective_terms(target):
    """Return all contiguous one-, two- and three-token phrases in an objective."""
    tokens = words(target)
    return {" ".join(tokens[start:start + size])
            for size in (1, 2, 3) for start in range(len(tokens) - size + 1)}


def match(query, record):
    """Return a deterministic match rank/reason for an exact ID or title/alias phrase.

    Prefer exact IDs, then multiword phrases, then adjacent sufficiently long
    terms. Return None on a miss; summaries and arbitrary source text are not searched.
    """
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


def candidates(target, rows, *, objective=True, exact=True, history=True):
    """Return sorted ranked record matches, including permitted capability evidence matches.

    Skip taxonomy. Linked evidence contributes exact-ID matches or explicit
    aliases; ties prefer direct matches. This is lexical discovery, not inference.
    """
    matches = []
    for key, (_, _, item) in rows.items():
        if key == "taxonomy" or (not history and record_type(key) in HISTORY_TYPES):
            continue
        choices = []
        direct = match(target, item)
        if direct and ((direct[0] == 0 and exact) or (direct[0] != 0 and objective)):
            choices.append((*direct, ""))
        if history and record_type(key) == "capability":
            for link in item["evidence"]:
                evidence = rows[link["id"]][2]
                linked = match(target, evidence)
                if linked and ((linked[0] == 0 and exact) or (linked[0] != 0 and objective)) and ("aliases" in evidence or linked[0] == 0):
                    choices.append((*linked, evidence["id"]))
        if choices:
            rank, reason, source = min(choices, key=lambda choice: (choice[0], bool(choice[2]), choice[2]))
            matches.append((rank, key, reason, source))
    return sorted(matches)


def capped_output(blocks, max_bytes=OUTPUT_LIMIT):
    """Fit complete report blocks under max_bytes UTF-8 bytes with coverage and omission notices."""
    if max_bytes is None:
        return "\n".join([COVERAGE, *blocks])
    require(isinstance(max_bytes, int) and not isinstance(max_bytes, bool) and max_bytes >= MIN_PACKET,
            f"max-bytes must be at least {MIN_PACKET} UTF-8 bytes")
    lines = [COVERAGE]
    size = len((COVERAGE + "\n").encode("utf-8"))
    notice = f"Some entries omitted to fit the {max_bytes:,}-byte limit."
    space = max_bytes - len((notice + "\n").encode("utf-8"))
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


def suggest_record_ids(target, rows, *, include_history):
    """Return sorted catalog IDs sharing target's slug, respecting history visibility."""
    raw_slug = target.partition(":")[2] if ":" in target else target
    slug_key = raw_slug.strip().casefold()
    if not slug_key:
        return []
    return [
        key for key in sorted(rows)
        if key != "taxonomy"
        and (record_type(key) == "capability" or include_history)
        and key.partition(":")[2].casefold() == slug_key
    ]


def packet_output(blocks, budget, excluded, locators):
    """Fit complete packet entries in the UTF-8 byte budget with reserved notices.

    Deduplicate previously included source locators while preserving complete
    entries; report exclusions/omissions and account for final output newlines.
    """
    def notices(omitted):
        """Format exclusion and omission counts for the packet footer."""
        return f"Excluded IDs: {len(excluded)}. Entries omitted for budget: {omitted}."

    def size(line):
        """Count a line plus its trailing newline in UTF-8 bytes."""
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


def query(root, db, command, target, limit, *, budget=OUTPUT_LIMIT, exclude=(), target_build=None, sources=False, source=None, max_bytes=OUTPUT_LIMIT):
    """Render goal, show, history or context results from the generated catalog.

    Use query-local selected-source checks, explicit evidence/history status and
    bounded output; show also accepts max_bytes (or None for unlimited output),
    and context also supports exclusions and a byte budget. Optional legacy
    routes can suggest CVar/subsystem/metadata leads on a curated miss. Show
    sources/source expand only direct pinned evidence originals from verified
    buffers; source is a one-based authored index and budget includes stdout
    newline. Target-build matching is literal applicability information, not
    compatibility. Raise if the catalog table is absent; do not rebuild or
    mutate authored inputs.
    """
    expanding = sources or source is not None
    if expanding:
        require(command == 'show' and record_type(target) == 'evidence',
                'Source expansion requires show evidence:ID.')
        require(not (sources and source is not None), 'Conflicting source selectors.')
        require(max_bytes == OUTPUT_LIMIT, 'Conflicting output cap selectors.')
        require(MIN_PACKET <= budget <= MAX_PACKET, 'Invalid expansion byte budget.')
        for feature in ('exact_lookup', 'research_history', 'original_reads'):
            features.require(root, feature)
    if command == 'show' and not expanding and max_bytes is not None:
        require(isinstance(max_bytes, int) and not isinstance(max_bytes, bool) and max_bytes >= MIN_PACKET,
                f'max-bytes must be at least {MIN_PACKET} UTF-8 bytes')
    policy = features.inspect(root)['effective']
    gate = {'show': 'exact_lookup', 'history': 'research_history', 'context': 'context_packets'}
    if command in gate:
        features.require(root, gate[command])
    if command == 'show' and record_type(target) in HISTORY_TYPES:
        features.require(root, 'research_history')
    if command == 'goal' and not any(policy[key] for key in
                                      ('exact_lookup', 'objective_matching', 'objective_routes')):
        raise ValueError('Feature disabled: goal retrieval (context/features.json).')
    catalog_enabled = policy['exact_lookup'] or policy['objective_matching'] or policy['research_history']
    rows = {}
    if catalog_enabled:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'knowledge'").fetchone():
            raise ValueError("Build the context index to enable catalog retrieval.")
        rows = {key: (path, sha, json.loads(body))
                for key, path, sha, body in db.execute("SELECT * FROM knowledge ORDER BY id")}
    if not rows and not policy['objective_routes']:
        message = 'No curated knowledge records. Use search for indexed documentation and source.'
        return (packet_output([[message]], budget, (), set())
                if command == 'context' and not catalog_enabled else message)
    check = SourceCheck(root)
    excluded = set()
    exclusion = (re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, sorted(set(exclude)))) + r")(?![\w-])",
                            re.IGNORECASE) if exclude else None)
    exclude = set(exclude)
    superseded = {link["id"]: (key, link["reason"]) for key, (_, _, item) in rows.items()
                  for link in item.get("supersedes", [])}

    def record_status(key):
        """Return a catalog-input freshness warning for key, or None when its bytes verify."""
        path, sha, _ = rows[key]
        state = check.status(path, sha)
        return None if state == "verified" else f"{key}: Catalog input {state} [{path}]. {REBUILD}"

    def allowed(key):
        """Test packet exclusions and remember explicitly excluded record IDs for notices."""
        if key in exclude:
            excluded.add(key)
            return False
        return True

    def related(item):
        """Return direct capability or finding evidence IDs, or an empty list for other records."""
        kind = record_type(item["id"])
        if kind == "capability":
            return [link["id"] for link in item["evidence"]]
        if kind == "finding":
            return item["evidence"]
        return []

    def history_status(key):
        """Describe supersession while checking successor freshness and respecting excluded IDs."""
        if not policy["research_history"] or key not in superseded:
            return None
        successor, reason = superseded[key]
        stale = record_status(successor)
        if not allowed(successor):
            return "Historical supersession requires review." if stale else "Historical record (superseded)."
        if stale:
            return f"Historical supersession requires review. {stale}"
        return f"Historical record superseded by {successor}. Reason: {reason}"

    def evidence_details(key):
        """Render an observation with source locators, history and source-review warnings."""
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
        """Return review notices for an observation or experiment original-source reference list."""
        refs = item.get("sources", item.get("originals", []))
        return [problem for ref in refs if (problem := check.locator(ref, problems_only=True))]

    def current_evidence(key):
        """Test that evidence is unsuperseded and its record and original references verify."""
        return key not in superseded and not record_status(key) and not source_problems(rows[key][2])

    def conflict_details(item):
        """Report current opposing experiments with matching research scope and condition sets.

        Compare only non-inconclusive outcomes; preserve uncertainty for unknown
        build/target and avoid exposing excluded conflict IDs.
        """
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
        """Format recorded target/build and optional literal target-build applicability."""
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
        """Render scoped research/history details with evidence checks and optional procedures/routes."""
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
        """Render taxonomy, validation, linked evidence and implementation routes for a capability."""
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
            if not policy["research_history"]:
                # Keep source checks independent of history assistance.
                lines.extend(source_problems(rows[link["id"]][2]))
                continue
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
        """Delegate exact CVar rendering to the domain adapter after enforcing its profile."""
        if not policy["cvar_lookup"] or "cvars" not in item:
            return []
        require(legacy_profile(), "capability field 'cvars' requires the unreal-engine profile")
        from .context_unreal_engine import cvar_details as domain_details
        return domain_details(item, db, check)

    def packet(blocks):
        """Remove blocks containing excluded IDs, then fit entries and deduplicated locators to the budget."""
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
        """Render a compact primary record with its first permitted evidence or question route."""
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
        for link in support if policy["research_history"] else ():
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
        """Return question checks or capability CVar/implementation follow-ups for a packet."""
        item = rows[key][2]
        if record_type(key) == "question":
            return [f"Next check for {key}: {item['next_check']}",
                    *(check.locator(ref) for ref in item["routes"][1:])]
        lines = cvar_details(item)
        if item.get("implementation"):
            lines.extend([f"Source follow-up for {key}", *(check.locator(ref) for ref in item["implementation"])])
        return lines

    def history_and_packets(matches, no_match):
        """Expand ranked direct/linked research into bounded history reports or context packets."""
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
                    for link in related(rows[key][2]) if policy["research_history"] else ():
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

    stale = record_status("taxonomy") if "taxonomy" in rows else None
    if stale:
        return (expansion_notice(stale, budget) if expanding else
                packet([[stale]]) if command == "context" else
                capped_output([stale], max_bytes=max_bytes if command == "show" else OUTPUT_LIMIT))
    if command == "show":
        if target == "taxonomy" or target not in rows:
            suggestions = suggest_record_ids(target, rows, include_history=policy["research_history"])
            if suggestions:
                message = f"Unknown record ID '{target}'. Did you mean {', '.join(suggestions)}? Use goal to find stable catalog IDs."
            else:
                message = "Unknown record ID. Use goal to find stable catalog IDs."
            return expansion_notice(message, budget) if expanding else capped_output([message], max_bytes=max_bytes)
        item = rows[target][2]
        if record_type(target) in HISTORY_TYPES:
            features.require(root, "research_history")
        if expanding:
            stale = record_status(target)
            if stale:
                return expansion_notice(stale, budget)
            if source is not None:
                require(isinstance(source, int) and 1 <= source <= len(item['sources']),
                        'Source index outside authored source list.')
            return expand_sources(target, item, check, budget, source=source)
        details = (capability_details(item, full=True) if target.startswith("capability:")
                   else research_details(target, full=True))
        return capped_output(details, max_bytes=max_bytes)

    matches = candidates(target, rows, objective=policy['objective_matching'],
                         exact=policy['exact_lookup'], history=policy['research_history'])
    no_match = "No curated match. Try a specific task phrase, or use search for a known symbol."
    exact = matches and matches[0][0] == 0
    if policy["objective_routes"] and command != "history" and not exact:
        from .context_unreal_engine import objective_concepts, candidate_references
        concepts, selector, ambiguity = objective_concepts(objective_terms(target))
        if ambiguity:
            return packet([[ambiguity]]) if command == "context" else capped_output([ambiguity])
        if not matches:
            matches = [entry for entry in concepts if entry[1] in rows
                       and policy['objective_matching']
                       and (policy['research_history'] or record_type(entry[1]) == 'capability')]
            if not matches and selector and command == "context" and policy["cvar_lookup"] and policy["lexical_search"]:
                return packet([["No curated match."], *candidate_references(root, db, check, selector)])
            subsystem_key = None
            if policy['subsystem_discovery'] and command in ('goal', 'context'):
                from .context_subsystem import identify
                subsystem_key = identify(target)
            if not matches and subsystem_key and re.search(
                    r"\b(performance|quality|settings?|controls?|cvars?|tuning|tune|memory|resource|resources)\b",
                    target, re.I):
                line = f"No curated match. Explore CVar subsystem: subsystem {subsystem_key} (grouped cache overview)."
                return packet([[line]]) if command == "context" else capped_output([line])
            if not matches and policy["metadata_retrieval"] and command in ("goal", "context"):
                from .context_research_routes import metadata_leads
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


def bounded_text(value, size):
    """Return UTF-8 text within size bytes, marking any truncation explicitly."""
    raw = value.encode('utf-8')
    if len(raw) <= size:
        return value
    return raw[:max(0, size - 3)].decode('utf-8', errors='ignore') + '…'


def expansion_notice(message, budget):
    """Bound a source-expansion diagnostic, counting coverage and the CLI newline."""
    suffix = '\n' + COVERAGE
    return bounded_text(message, budget - len(suffix.encode('utf-8')) - 1) + suffix


def source_passage(check, ref):
    """Verify one pinned reference and choose a passage from the verified byte buffer.

    Return (metadata, numbered lines) without exposing changed, historically
    mismatched, undecodable or unresolved originals. The shared SourceCheck owns
    containment, read allowance and per-path buffer reuse.
    """
    from .context_passages import passage

    state = check.status(ref['path'], ref['build_sha256'])
    if state != 'verified':
        return f'Source {state}; text withheld. {REBUILD}', []
    if ref['sha256'] != ref['build_sha256']:
        return 'Authored pin mismatch (historical revision); text withheld. Review pin; build and check.', []
    raw = check.buffers[ref['path']]
    try:
        text = raw.decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')
    except UnicodeDecodeError:
        return 'UTF-8 decoding problem; text withheld.', []
    count = text.count(ref['anchor'])
    line = anchor_line(raw, ref['anchor'])
    if line is None:
        count = max(2, count) if count else 0
    if count != 1:
        return f'{"Missing" if count == 0 else "Ambiguous"} literal anchor ({count} matches); text withheld.', []
    first, last, boundary = passage(text, ref['path'], ref['anchor'], line)
    lines = text.splitlines()
    location = (f'Resolved unit: Lua function, lines {first}–{last}'
                if boundary == 'resolved unit: Lua function' else
                f'Current lines {first}–{last}; {boundary}')
    return (f'Authored pin matching; {location}.',
            [f'{n}: {lines[n - 1]}' for n in range(first, last + 1)])


def expand_sources(key, item, check, budget, *, source=None):
    """Render direct evidence originals fairly within an inclusive UTF-8 stdout budget.

    Allocate each source an equal preview opportunity before upgrading any source
    to a larger passage. Complete units are preferred when they fit. Metadata and
    oversized lines have explicit truncation labels; truncated locators are never
    offered as executable commands. Selection reads only the chosen original.
    """
    refs = list(enumerate(item['sources'], 1))
    if source is not None:
        refs = [refs[source - 1]]
    selector = source or 1
    command = f'stratum show {key} --source {selector} --budget 16384'
    continuation = (command if len(command.encode('utf-8')) <= 120 else
                    f'repeat this show with --source {selector} --budget 16384')
    footer = f'Omitted/clipped passages: {continuation}\n' + COVERAGE
    compact = f'{bounded_text(key, 60)}: {len(refs)} source(s) omitted.\n' + footer
    if len(compact.encode('utf-8')) + 1 > budget:
        compact = f'Sources omitted. Use --source {selector} --budget 16384 on this evidence ID.\n' + COVERAGE
    header = f'{key} — source {source}' if source is not None else (
        f'{key} ({item["mode"]})\n{item["summary"]}\nScope: {item["scope"]}')
    available = budget - len((header + '\n\n\n\n' + footer).encode('utf-8')) - 1
    if available < 160 * len(refs):
        return compact
    entries = []
    for number, ref in refs:
        metadata, lines = source_passage(check, ref)
        prefix = (f'Source {number}: {bounded_text(ref["path"], 220)}\n'
                  f'Literal anchor: {bounded_text(ref["anchor"], 140)}\n{metadata}')
        entries.append((prefix, lines))

    def render(entry, allowance):
        """Render a complete passage or explicitly clipped original-line prefix."""
        prefix, lines = entry
        if lines:
            prefix += '\nDisplayed passage complete.'
        full = '\n'.join([prefix, *lines])
        if len(full.encode('utf-8')) <= allowance:
            return full
        prefix = prefix.replace('Displayed passage complete.', 'Displayed passage incomplete.')
        marker = '\nPassage clipped to budget.'
        room = allowance - len(marker.encode('utf-8'))
        if len(prefix.encode('utf-8')) > room:
            return bounded_text(prefix, max(3, room)) + marker
        result = prefix
        for line in lines:
            if len((result + '\n' + line).encode('utf-8')) > room:
                spare = room - len((result + '\n').encode('utf-8'))
                if spare >= 32:
                    result += '\n' + bounded_text(line, spare - 20) + ' [line truncated]'
                break
            result += '\n' + line
        return result + marker

    # Count separators independently so every trial renderer receives a real cap.
    available -= 2 * (len(entries) - 1)
    available -= len(str(refs[-1][0])) - len(str(selector))
    share = min(650, available // len(entries))
    blocks = [render(entry, share) for entry in entries]
    remaining = available - sum(len(block.encode('utf-8')) for block in blocks)
    upgrades = sorted(range(len(entries)), key=lambda i: (
                      'Resolved unit: Lua function' not in entries[i][0],
                      len('\n'.join([entries[i][0], *entries[i][1]]).encode('utf-8'))
                      - len(blocks[i].encode('utf-8'))))
    for i in upgrades:
        entry = entries[i]
        allowance = len(blocks[i].encode('utf-8')) + remaining
        replacement = render(entry, allowance)
        remaining -= len(replacement.encode('utf-8')) - len(blocks[i].encode('utf-8'))
        blocks[i] = replacement
    clipped = [number for (number, _), block in zip(refs, blocks) if 'clipped to budget' in block]
    if clipped:
        footer = footer.replace(f'--source {selector}', f'--source {clipped[0]}')
    if not clipped:
        footer = 'All selected source results returned.\n' + COVERAGE
    return header + '\n\n' + '\n\n'.join(blocks) + '\n\n' + footer
