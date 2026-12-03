#!/usr/bin/env python3
"""Draft and locally check authored knowledge before publishing the full index."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import context_knowledge as knowledge

ROOT = Path(__file__).resolve().parent.parent
TYPES = ("capability", *knowledge.HISTORY_TYPES)


def template(kind, identifier):
    """Return a draft schema-v1 record for a supported kind and identifier.

    Empty fields are intentional authoring placeholders, not valid knowledge.
    Validate kind with ValueError; identifier/content validation happens on check.
    """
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


def check(root, names):
    """Validate selected records and forward dependencies without publishing an index.

    Names must identify JSON records directly under context/knowledge/. Build an
    in-memory catalog with required taxonomy and any referenced CVar cache entries,
    then strictly verify pins/anchors on selected records. Return counts of selected
    records, dependencies and checked references. Linked historical pins are not
    all strictly rechecked. Raise on invalid inputs; write no catalog files.
    """
    selected = []
    for name in names:
        path = knowledge.workspace_path(root, name)
        knowledge.require(path.parent == root / knowledge.DIRECTORY and path.suffix == ".json"
                          and path.name != "taxonomy.json", f"expected a record in {knowledge.DIRECTORY}: {name}")
        knowledge.require(path.is_file(), f"missing record: {name}")
        selected.append(path)
    paths = linked_paths(root, selected)
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE cvars(name TEXT PRIMARY KEY, path TEXT)")
        cache = root / "reference/cvars/cvar-cache.tsv"
        wanted = set()
        for path in paths:
            record = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(record, dict) and str(record.get("id", "")).startswith("capability:"):
                wanted.update(record.get("cvars", []))
        indexed = {}
        if wanted:
            with cache.open(encoding="utf-8") as source:
                for line in source:
                    name = line.split("\t", 1)[0].replace("\\t", "\t").replace("\\n", "\n")
                    if name in wanted:
                        db.execute("INSERT INTO cvars VALUES (?,?)", (name, "reference/cvars/cvar-cache.tsv"))
            indexed["reference/cvars/cvar-cache.tsv"] = {"sha256": knowledge.digest(cache.read_bytes())}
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


def main():
    """Dispatch types, template, ref or focused check and print their results.

    References use unique original anchors and computed hashes. Exit nonzero for
    schema, path, reference, I/O or SQLite errors; templates are printed unsaved.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("types")
    draft = sub.add_parser("template", help="print a JSON draft; fill placeholders before checking")
    draft.add_argument("kind", choices=TYPES)
    draft.add_argument("id")
    ref = sub.add_parser("ref", help="print a source reference after a unique literal anchor check")
    ref.add_argument("path")
    ref.add_argument("anchor")
    ref.add_argument("--unpinned", action="store_true", help="for question routes or implementation leads")
    validate = sub.add_parser("check", help="check selected records and forward links, without rebuilding")
    validate.add_argument("paths", nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "types":
            print("\n".join(TYPES))
        elif args.command == "template":
            print(json.dumps(template(args.kind, args.id), indent=2, ensure_ascii=False))
        elif args.command == "ref":
            item = {"path": args.path, "anchor": args.anchor}
            sha, _, line = knowledge.inspect_reference(ROOT, item, pinned=False, strict=True)
            if not args.unpinned:
                item["sha256"] = sha
            print(json.dumps(item, indent=2, ensure_ascii=False))
            print(f"Resolved line {line}.", file=sys.stderr)
        else:
            if not (ROOT / knowledge.TAXONOMY).is_file():
                parser.exit(1, f"Missing {knowledge.TAXONOMY}. Run python3 tools/context_demo.py DEST "
                            "for a demo, or see README.md for local inputs.\n")
            selected, linked, references = check(ROOT, args.paths)
            print(f"Local check passed: {selected} selected record(s), {linked} linked record(s), "
                  f"{references} selected reference(s). Full catalog build/check still required for publication.")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.exit(1, f"Authoring error: {error}\n")


if __name__ == "__main__":
    main()
