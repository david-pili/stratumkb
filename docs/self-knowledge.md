# StratumKB's own knowledge base

This checkout is a colocated engineering knowledge workspace for developing
StratumKB. It reuses the existing tools and schemas; no separate checkout,
external source root or domain corpus is required. The application itself is installed in an external virtualenv.

`context/workspace.json` selects the project overview, objectives, agent
instructions, roadmap, documentation, planning, implementation, tests and a
generated function reference.
Planning documents describe intent and historical execution state; confirm
current behavior against implementation and appropriate checks. Optional
Unreal Engine profile implementation is searchable source, but its private artifacts are
not present or required for this workspace.

Run these commands from any directory by setting `STRATUMKB_KNOWLEDGE_ROOT` or passing `--knowledge-root PATH` (before or after the subcommand), and setting the engineering profile for each process so an inherited domain profile cannot change the workflow:

```sh
export STRATUMKB_KNOWLEDGE_ROOT="$(pwd -P)"
stratum tooldocs
stratum tooldocs --check
STRATUMKB_PROFILE=engineering stratum build
STRATUMKB_PROFILE=engineering stratum check
STRATUMKB_PROFILE=engineering stratum search engineering_files --kind source --limit 3 --chars 600
STRATUMKB_PROFILE=engineering stratum search supersession --kind doc --limit 3 --chars 600
STRATUMKB_PROFILE=engineering stratum search 'resolve portable' --kind doc --limit 3 --chars 600
```

For fast refreshes after editing source or documentation files when an index already exists, run `STRATUMKB_PROFILE=engineering stratum build --changed` (which updates only changed files when compatible and safely falls back to a full build otherwise), followed by `STRATUMKB_PROFILE=engineering stratum check`. Use `stratum check --exit-zero-on-stale` (or `--warn-only`) when you want `STALE:` diagnostics printed without a nonzero exit code.

Use `check` before the first indexed reuse; reuse that result while inputs
remain unchanged. Review changed inputs and rebuild/check (`build --changed` or `build`, then `check`) after a coherent
batch of source, documentation or knowledge changes. Generated indexes and
sidecars remain ignored by Git and must be rebuilt in a fresh checkout.
The configuration and future authored records are versioned.

## Function documentation

Production `src/stratumkb/*.py` functions, methods, classes and modules carry source
docstrings. Document purpose, meaningful inputs/outputs, side effects, failure
conditions and applicability limits; simple helpers need only a short summary.
Tests and fixtures are outside this documentation coverage.

`stratum tooldocs` parses these files using Python's AST
without importing or executing them, and atomically writes the ignored
`context/tooling-reference.md`. It includes module summaries, qualified names
(including nested functions), normalized signatures, docstrings, source paths
and definition lines, and whole-file SHA-256 identities. It fails with source
locations for missing documentation or syntax errors, preserving prior output.
Do not edit the generated reference or its hashes manually.

Generate the reference before building the KB in a fresh checkout: the explicit
configured file must exist. After production tool changes, regenerate (`stratum tooldocs`), rebuild (`stratum build --changed` or `stratum build`),
and check (`stratum check`) the index. Before indexed reuse of function documentation, run both
the generator's `--check` and the index's `check`. The generator check validates
coverage and exact reference freshness without writing; an index check alone
cannot detect a stale reference that was reindexed unchanged.

Generated output is stable across checkout locations for identical sources
and the same Python version. AST signature formatting can differ between
Python versions; regenerate with the current interpreter in that case. Source
links are relative to the Markdown file, with `#L` definition-line fragments;
use the printed repository path and line with `stratum read` to
inspect originals. The reference is static documentation and cannot establish
runtime behavior or installed-build compatibility. It uses existing document
search and creates no authored capability or finding records.

This reference is a local development resource, not a demo runtime dependency.
For snapshot evaluation of this self-KB, supply the built wheel with `--tool-wheel PATH`, generate and check the ignored
reference for the selected committed sources before freezing, explicitly
include it with `--include-knowledge context/tooling-reference.md`, and check
it in the prepared workspace before reuse. Snapshot preparation rebuilds the
text index but does not run arbitrary artifact generators. If a candidate
changes tool sources, regenerate/check the reference in each prepared arm and
account for that additional derived change in the evaluation procedure; do
not treat the resulting workspace as unchanged under its old trial manifest.

## Authored research

The KB includes its first authored finding,
`finding:feature-ablation-invariants`, with pinned implementation/test evidence.
Retrieve it with `goal 'compare feature arms'` or `history 'feature ablation'`.
It distinguishes evidence identity across arms from evidence integrity within
enabled results; its scope is static inspection and synthetic fixtures, not agent
performance or shell isolation. Use lexical search and direct source inspection
for other objectives. A retrieval miss does not establish absent functionality.

When an investigation yields a reusable mechanism, controlled result,
meaningful failure or actionable unknown, retrieve related work first and
preserve the discovery in `context/knowledge/`. Create a small taxonomy when
the first record warrants one, generate references with `stratum author
ref`, and validate records with `stratum author check` before publishing.
Follow [knowledge authoring](knowledge.md#authoring-workflow) for exact
schemas and evidence rules. Avoid duplicating documentation as research.

Next work: reuse and extend the existing finding when investigating feature
comparisons; preserve other worthwhile discoveries with actual evidence and limitations. This
setup does not begin an implementation milestone or establish retrieval
quality or agent productivity improvements.
