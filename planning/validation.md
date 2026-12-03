# Documentation validation

Validated 2026-11-29 against implementation baseline `5c93f5f`, with Python 3.15.2, Git and local SQLite on Linux. This task changed documentation/planning only. CI specifies Python 3.12; that interpreter was not independently run here.

## Executed checks

| Check | Result | Scope |
| --- | --- | --- |
| `python3 -m unittest discover -s tools -p 'test_*.py'` | 28 passed | Paths/profiles, authoring, demo, snapshots, metadata and code references |
| `python3 -m unittest discover -s tests -p 'test_*.py'` | 17 passed | Artifact consolidation, capture plans, variants, rejection and publication safety |
| CLI help inspection | Passed | All eight generic and eight optional index commands; author, snapshot, demo and consolidator entry points |
| Disposable demo workflow | Passed | Build/check, source/doc search, original read, author reference, no-curated-answer behavior |
| Knowledge examples | All three passed focused check, full build/check | JSON fences in `docs/knowledge.md` loaded unchanged; exact evidence/capability retrieval, history and exclusions exercised |
| Bounded packet | 461/1800 UTF-8 bytes | Documented retry-policy example with authored records |
| Snapshot procedure | Freeze, prepare, verify passed | Committed demo inputs frozen before trial authoring; baseline rebuilt independently |
| Documentation structure | Passed | Local Markdown links/fragments and concrete implementation/test path references checked; Git whitespace check passed |

The tool suite emitted Python 3.15 `ResourceWarning` messages about unclosed SQLite connections while still passing. No production fix was attempted in this documentation task.

Disposable checks used `/tmp/stratumkb-doc-validation-20261129`; command/byte results are in its `documentation-checks.json`, with the driver at `/tmp/stratumkb-validate-docs.py`. These are temporary evidence, not canonical inputs or required future resources. Reproduce with the README demo, knowledge examples and evaluation commands in a fresh destination. Existing regression suites cover docs-only operation, source relocation/staleness and optional profile behavior; these were not replaced by new documentation-only tests.

## Review and completion audit

- [Architecture](../docs/architecture.md): component responsibilities checked against index/path/catalog modules; source identity, generated representations, freshness and distinct publication paths inspected.
- [Retrieval](../docs/retrieval.md): parser arguments checked, generic examples executed; optional metadata/subsystem/code behavior corroborated by source and synthetic regressions. General semantic discovery and generic symbol resolution are explicitly unavailable.
- [Knowledge](../docs/knowledge.md): field sets, enums, evidence promotion, source pinning and supersession checked against validators and author utilities. Templates remain drafts, not valid empty records.
- [Artifacts](../docs/artifacts.md): consolidation and metadata selection inspected; new capture-plan/extractor incompatibility and historical attribution separated from current runtime claims. Generation is planned.
- [Evaluation](../docs/evaluation.md): original isolation workflow preserved; snapshot implementation/tests reviewed. No telemetry or productivity improvement claimed.
- [Adapters](../docs/domain-adapters.md): reusable/configurable/coupled components inventoried. [Plan](implementation.md) starts from the existing generic demo, with three gated milestones and separate future options.
- [README](../README.md), [roadmap](../TODO.md) and [handoff](handoff.md): responsibilities separated, links reconciled, next concrete task explicit. User-provided operational instructions and project goal preserved.

No private Unreal/UE4SS corpus, game runtime, new artifact generation, agent engineering comparison or held-out benchmark was executed. Restoring private originals and running corpus verify/metadata build/check would be required for real-corpus validation; controlled runtime experiments would still be required for behavior. These limits do not block the documentation deliverable. Stop here; M1 requires subsequent implementation authorization.

## Self-KB function documentation

Validated 2026-12-02 on Python 3.15.2 and SQLite 3.54.1. This separately
authorized change adds function documentation and a local AST reference
generator; it does not start M1–M3.

- All 37 tool tests and 17 consolidation tests passed. Nine generator tests
  cover nonexecution of inspected source, qualified nested/async definitions,
  methods/classes, complex/type-parameter signatures, exclusion of tests and
  fixtures, deterministic relocation, missing documentation/syntax errors,
  stale/missing/modified output, CLI exit status, symlink rejection and atomic
  replacement failure. Coverage of actual production modules runs in the
  normal tool test suite without writing a reference.
- An AST comparison against the preceding commit, excluding docstrings,
  matched all 12 existing production modules. This verifies the scope of the
  source edits; it does not independently prove the descriptions' correctness.
- `python3 tools/context_tooldocs.py` generated 158 definition entries across
  13 modules; `--check` passed. The generated file is ignored, reproducible
  from source and separately checked from the text index.
- Engineering index build/check passed. Searching `resolve portable` with
  `--kind doc` retrieved `workspace_path` in the generated reference; an
  original-source read resolved the referenced definition and contract.
- Git whitespace checks passed. The previously documented SQLite connection
  ResourceWarnings remain on Python 3.15. No Python 3.12 execution, private
  artifact replay, retrieval relevance benchmark or productivity comparison
  was performed.
