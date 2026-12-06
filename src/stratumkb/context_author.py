#!/usr/bin/env python3
"""Draft and locally check authored knowledge before publishing the full index."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from importlib.resources import files

from . import context_knowledge as knowledge
from . import context_features as features
from .context_paths import legacy_profile

TYPES = ("capability", *knowledge.HISTORY_TYPES)


def schema(root, kind):
    """Return a standalone Draft 2020-12 schema for one record kind or taxonomy.

    Load the packaged authoring reference without requiring an index. Enforce
    the templates feature switch and reject unsupported kinds with ValueError.
    Source and cross-record checks remain the runtime validator's responsibility.
    """
    features.require(root, 'templates')
    kinds = (*TYPES, 'taxonomy')
    knowledge.require(kind in kinds, f"supported types: {', '.join(kinds)}")
    reference = json.loads(files('stratumkb').joinpath('resources/knowledge.schema.json').read_text(encoding='utf-8'))
    return {
        '$schema': reference['$schema'],
        'title': f'StratumKB {kind} authoring, schema version 1',
        'description': reference['description'],
        '$ref': f'#/$defs/{kind}',
        '$defs': {name: value for name, value in reference['$defs'].items()
                  if name not in kinds or name == kind},
    }


def template(root, kind, identifier):
    """Return a draft schema-v1 record for a supported kind and identifier.

    Empty fields are intentional authoring placeholders, not valid knowledge.
    Validate kind with ValueError; identifier/content validation happens on check.
    """
    features.require(root, 'templates')
    knowledge.require(kind in TYPES, f"supported types: {', '.join(TYPES)}")
    knowledge.require(identifier.startswith(kind + ":"), f"ID must start with {kind}:")
    knowledge.slug(identifier.partition(":")[2])
    base = {"schema_version": 1, "id": identifier, "title": "", "summary": "", "scope": ""}
    if kind == "capability":
        base.update(domains=[], mechanisms=[], aliases=[], validation="", evidence=[])
    elif kind == "evidence":
        base.update(kind="observation", mode="", sources=[])
    elif kind == "experiment":
        base.update(claim="", target=None, build=None, procedure=[], conditions=[], result="",
                    outcome="", originals=[])
    elif kind == "finding":
        base.update(claim="", target=None, build=None, validation="", evidence=[])
    else:
        base.update(next_check="", routes=[])
    return base


def linked_paths(root, selected):
    """Return selected record paths plus transitive forward evidence/supersession links.

    Scan record IDs to resolve dependencies; preserve selected parse errors as
    ValueError and let catalog validation diagnose dangling or ambiguous content.
    Unrelated malformed JSON is skipped during dependency discovery.
    """
    available = {}
    for path in knowledge.inputs(root):
        if path.name == "taxonomy.json":
            continue
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # The selected record will report its own parse failure.
        if isinstance(record, dict) and isinstance(record.get("id"), str):
            available.setdefault(record["id"], path)
    queue = list(selected)
    seen = set()
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ValueError(f"{path.relative_to(root)}: {error}") from error
        if not isinstance(record, dict):
            continue
        for entry in record.get("evidence", []):
            key = entry.get("id") if isinstance(entry, dict) else entry
            if isinstance(key, str) and key in available:
                queue.append(available[key])
        for entry in record.get("supersedes", []):
            if isinstance(entry, dict) and entry.get("id") in available:
                queue.append(available[entry["id"]])
    return sorted(seen)


def validate_taxonomy(root):
    """Validate context/knowledge/taxonomy.json schema and facet uniqueness."""
    taxonomy, sha, size = knowledge.load_json(root, knowledge.TAXONOMY)
    knowledge.fields(taxonomy, ("schema_version", "domains", "mechanisms"))

    def facet(value):
        """Validate an independent taxonomy facet entry with exactly an id and label."""
        knowledge.fields(value, ("id", "label"))
        knowledge.slug(value["id"])
        knowledge.string(value["label"])

    for key in ("domains", "mechanisms"):
        knowledge.sequence(taxonomy[key], facet)
        seen = {item["id"] for item in taxonomy[key]}
        knowledge.require(len(seen) == len(taxonomy[key]), f"duplicate {key} ID")
    return taxonomy, sha, size


def resolve_batch_references(root, text, *, unpinned=False):
    """Resolve tab-delimited PATH<tab>ANCHOR[<tab>MODE] batch lines with a shared file cache.

    Skip blank or whitespace-only lines while preserving 1-based line numbers for
    diagnostics. Collect all parsing and reference validation errors across all
    lines before raising ValueError.
    """
    cache = {}
    items = []
    errors = []
    nonempty = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        nonempty += 1
        parts = line.split("\t")
        if len(parts) < 2 or len(parts) > 3:
            errors.append(f"line {lineno}: expected PATH<tab>ANCHOR")
            continue
        path, anchor = parts[0], parts[1]
        if not path.strip() or not anchor.strip():
            errors.append(f"line {lineno}: path and anchor must be nonempty")
            continue
        line_unpinned = unpinned
        if len(parts) == 3:
            mode = parts[2].strip()
            if mode in ("unpinned", "--unpinned"):
                line_unpinned = True
            elif mode in ("pinned", "--pinned"):
                if unpinned:
                    errors.append(f"line {lineno}: cannot request pinned mode when --unpinned is set")
                    continue
                line_unpinned = False
            else:
                errors.append(f"line {lineno}: unsupported batch mode '{mode}'")
                continue
        item = {"path": path, "anchor": anchor}
        try:
            sha, _, _ = knowledge.inspect_reference(root, item, pinned=False, strict=True, cache=cache)
        except (OSError, ValueError) as error:
            errors.append(f"line {lineno}: {error}")
            continue
        if not line_unpinned:
            item["sha256"] = sha
        items.append(item)
    if errors:
        raise ValueError("\n".join(errors))
    if nonempty == 0:
        raise ValueError("batch input contains no reference lines")
    return items


def check(root, names=None):
    """Validate selected or all authored records and forward links without publishing an index.

    When names is empty or omitted, discover all JSON record files directly under
    context/knowledge/ (excluding taxonomy.json). Always validate taxonomy.json,
    even when zero record files exist. Build an in-memory catalog with any
    referenced CVar cache entries, then strictly verify pins/anchors on selected
    records. Return counts of selected records, dependencies and checked
    references. Linked historical pins are not all strictly rechecked. Raise on
    invalid inputs; write no catalog files.
    """
    features.require(root, 'local_validation')
    if not names:
        names = sorted(
            p.relative_to(root).as_posix()
            for p in (root / knowledge.DIRECTORY).glob("*.json")
            if p.is_file() and p.name != "taxonomy.json"
        )
    selected = []
    for name in names:
        path = knowledge.workspace_path(root, name)
        knowledge.require(path.parent == root / knowledge.DIRECTORY and path.suffix == ".json"
                          and path.name != "taxonomy.json", f"expected a record in {knowledge.DIRECTORY}: {name}")
        knowledge.require(path.is_file(), f"missing record: {name}")
        selected.append(path)
    paths = linked_paths(root, selected)
    if not paths:
        validate_taxonomy(root)
    with closing(sqlite3.connect(":memory:")) as db:
        indexed = {}
        if legacy_profile():
            from .context_unreal_engine import author_cvars
            indexed = author_cvars(root, db, paths)
        knowledge.build_catalog(root, db, indexed, record_paths=paths)
    checked = 0
    for path in selected:
        record = json.loads(path.read_text(encoding="utf-8"))
        for key, pinned in (("sources", True), ("originals", True), ("routes", False), ("implementation", False)):
            for number, ref in enumerate(record.get(key, []), 1):
                try:
                    knowledge.inspect_reference(root, ref, pinned=pinned, strict=True)
                except (OSError, ValueError) as error:
                    raise ValueError(f"{path.relative_to(root)} {key}[{number}]: {error}") from error
                checked += 1
    return len(selected), len(paths) - len(selected), checked


def main(root, argv=None):
    """Dispatch types, schema, template, ref or focused check and print results.

    References use unique original anchors and computed hashes. Exit nonzero for
    schema, path, reference, I/O or SQLite errors; templates are printed unsaved.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("types")
    specification = sub.add_parser("schema", help="print the JSON Schema for a record type or taxonomy")
    specification.add_argument("kind", choices=(*TYPES, 'taxonomy'))
    draft = sub.add_parser("template", help="print a JSON draft; fill placeholders before checking")
    draft.add_argument("kind", choices=TYPES)
    draft.add_argument("id")
    allowed_suffixes = ", ".join(sorted(knowledge.TEXT_SUFFIXES))
    read_limit_mib = knowledge.READ_LIMIT // (1024 * 1024)
    ref = sub.add_parser(
        "ref",
        help="print a source reference after a unique literal anchor check",
        description=(
            "Construct a pinned or unpinned source reference after verifying workspace containment, "
            f"an allowed text suffix, the {read_limit_mib} MiB file size limit, and a unique literal anchor."
        ),
        epilog=(
            f"Allowed cited text suffixes: {allowed_suffixes}. "
            f"Maximum file size: {read_limit_mib} MiB. "
            "--unpinned omits sha256 but applies the same suffix, size, and unique-anchor rules."
        ),
    )
    ref.add_argument(
        "path",
        nargs='?',
        help=f"workspace-relative path using an allowed cited text suffix ({allowed_suffixes}) within {read_limit_mib} MiB",
    )
    ref.add_argument("anchor", nargs='?', help="unique literal substring in the target file")
    ref.add_argument("--cvar", metavar='NAME', help="resolve an exact CVar from the Unreal Engine cache")
    ref.add_argument(
        "--unpinned",
        action="store_true",
        help="omit sha256 for question routes or implementation leads (applies the same suffix and unique-anchor rules)",
    )
    ref.add_argument(
        "--batch",
        action="store_true",
        help="read PATH<tab>ANCHOR[<tab>MODE] lines from stdin and output a JSON array",
    )
    validate = sub.add_parser("check", help="check selected or all records and forward links, without rebuilding")
    validate.add_argument("paths", nargs="*")
    args = parser.parse_args(argv)
    if args.command == 'ref':
        if args.batch:
            if args.cvar is not None or args.path is not None or args.anchor is not None:
                parser.error('ref --batch cannot be combined with PATH, ANCHOR, or --cvar')
        else:
            if args.cvar is not None and (args.path is not None or args.anchor is not None):
                parser.error('ref --cvar NAME cannot be combined with PATH ANCHOR')
            if args.cvar is None and (args.path is None or args.anchor is None):
                parser.error('ref requires PATH ANCHOR, --cvar NAME, or --batch')
    try:
        features.require(root, {'types': 'templates', 'schema': 'templates', 'template': 'templates',
                                'ref': 'references', 'check': 'local_validation'}[args.command])
        if args.command == "types":
            print("\n".join(TYPES))
        elif args.command == "schema":
            print(json.dumps(schema(root, args.kind), indent=2, ensure_ascii=False))
        elif args.command == "template":
            print(json.dumps(template(root, args.kind, args.id), indent=2, ensure_ascii=False))
        elif args.command == "ref":
            if args.batch:
                items = resolve_batch_references(root, sys.stdin.read(), unpinned=args.unpinned)
                print(json.dumps(items, indent=2, ensure_ascii=False))
                print(f"Resolved {len(items)} reference(s).", file=sys.stderr)
            else:
                if args.cvar is not None:
                    knowledge.require(legacy_profile(), 'ref --cvar requires the unreal-engine profile')
                    features.require(root, 'cvar_lookup')
                    from .context_unreal_engine import cvar_reference
                    item, line = cvar_reference(root, args.cvar)
                else:
                    item = {"path": args.path, "anchor": args.anchor}
                    sha, _, line = knowledge.inspect_reference(root, item, pinned=False, strict=True)
                    item['sha256'] = sha
                if args.unpinned:
                    del item['sha256']
                print(json.dumps(item, indent=2, ensure_ascii=False))
                print(f"Resolved line {line}.", file=sys.stderr)
        else:
            if not (root / knowledge.TAXONOMY).is_file():
                parser.exit(1, f"Missing {knowledge.TAXONOMY}. Run stratum demo DEST "
                            "for a demo, or see README.md for local inputs.\n")
            selected, linked, references = check(root, args.paths)
            print(f"Local check passed: {selected} selected record(s), {linked} linked record(s), "
                  f"{references} selected reference(s). Full catalog build/check still required for publication.")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.exit(1, f"Authoring error: {error}\n")


