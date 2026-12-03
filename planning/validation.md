# Validation record

## Unreal Engine profile rename

Validated 2026-12-02 on Linux with Python 3.15.2 and synthetic originals.

- The 46 tool tests and 17 consolidation tests passed with `STRATUMKB_PROFILE=engineering`. Profile tests exercise explicit and implicit Unreal selection, old-setting diagnostics, stale old profile markers, CVar behavior and engineering isolation. Snapshot tests freeze, prepare and verify legacy layouts using simulated old profile selection and current path handling.
- The tooling reference was regenerated and its separate freshness check passed; the engineering index was rebuilt and checked. The existing Python 3.15 SQLite connection `ResourceWarning`s remained; CI's Python 3.12 was not run locally.
- Original STALKER 2 corpus paths and capture identities remain unchanged. No private corpus, installed game or runtime behavior was available for validation; restore the originals and perform the documented corpus and metadata checks before relying on them.

## M1 implementation validation

Validated 2026-12-02 on Linux with Python 3.15.2, Git and SQLite FTS5. The pre-edit baseline at `c95fbd0` passed 28 tool tests and 17 consolidation tests; the baseline already emitted SQLite connection resource warnings.

| Check | Result | Scope |
| --- | --- | --- |
| Full tool suite | 33 passed | Existing regression coverage plus four profile-boundary tests and one legacy-path test |
| Consolidation suite | 17 passed | Synthetic corpus preservation/publication; no canonical corpus operations |
| Generic import independence | Passed | Explicit/default docs-only mode and engineering demo contain only five generic modules; subprocess guard rejects attempted domain imports during generic CLI checks |
| Generic workflow | Passed | Build/check, source/doc search, original read, pinned references, local evidence/capability/question checks, exact retrieval, goal/history, bounded packet, relocation and snapshot freeze/prepare/verify |
| CVar failure/publication | Passed | Engineering rejects field presence with/without cache; STALKER rejects malformed/empty lists, duplicates, unknown and wrong-case names; failed builds/checks preserve prior published bytes |
| STALKER compatibility comparison | Passed | Ten commands × two selections × two versions = 40 runs; outputs and all five generated file hashes match pre-M1 tools |
| Cache integrity | Passed | Exact capability-to-cache fingerprints/locators, changed-cache suppression, consistent escaped-name decoding, selected-row local validation and full-cache malformed-row rejection |
| Profile/path compatibility | Passed | Environment precedence, invalid profile, legacy path ownership, traversal/symlink containment, engineering rebuild cleanup and existing freshness/promotion tests |
| Git whitespace check | Passed | `git diff --check` |

Run the suites from the StratumKB root:

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

The compatibility comparison used the synthetic originals in `tools/test_context_profiles.py`, identical workspace paths, and tools copied before edits. It exercised build/check, local authoring, case-insensitive exact CLI lookup, doc/source search, subsystem discovery, goal, show and context for explicit and implicit STALKER selection. Database, manifest and three TSV hashes matched exactly. The temporary detailed command/output report is `/tmp/stratumkb-m1-baseline-5O1Py5/comparison.json`; it is supplementary, not a required input. Reproduce by copying tools from `c95fbd0` and the current checkout into independent disposable copies of that fixture and comparing outputs and published hashes.

The CVar field remains schema-version-1 optional syntax for STALKER only; engineering's new diagnostic is intentional. Focused authoring now validates shape before collecting names, closes its in-memory database, and decodes selected cache rows with the index parser, including literal escaped backslashes. Full builds still validate every cache row. Remaining shared branches explicitly preserve legacy paths, source classification, CLI dispatch and optional objective routes; no plugin interface or migration was introduced.

The full tool suite still emitted a SQLite connection `ResourceWarning` while passing. Python 3.12 CI was not independently executed locally. No private corpus, live game, paused hardening work, Nanite trial, telemetry or productivity evaluation was performed. M1 stops here; M2 is next.

## Documentation baseline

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

## Self-KB and M1 integration

Validated 2026-12-02 by merging main's completed M1 into the self-KB branch.
Conflicts retain main's lazy imports, profile guards and delegated CVar behavior;
seven new domain helpers receive source docstrings. The five-tool generic demo
and profile regressions are preserved.

- All 42 tool tests and 17 consolidation tests passed. Existing SQLite
  ResourceWarnings remain.
- All 12 production modules inherited from `origin/main` match its executable
  ASTs after removing docstrings; the reference generator remains branch-only.
- Reference generation/check passed with 166 definitions across 13 modules.
  Engineering index build/check, `resolve portable` documentation search and
  original `workspace_path` source navigation passed. Generated outputs remain
  ignored and reproducible; Git whitespace checks passed.
- Historical M1 and self-KB validation above retain their original scope. No
  private-corpus replay, Python 3.12 execution or productivity comparison was
  performed during integration. M2 implementation is not part of this merge.

## Source-only baseline

Validated on Python 3.15.2:

- `python3 -m unittest discover -s tools -p test_context_snapshot.py`: 5 passed.
- `python3 -m unittest discover -s tools -p 'test_*.py'`: 45 passed.
- `python3 -m unittest discover -s tests -p 'test_*.py'`: 17 passed.
- `git diff --check`: passed.

Focused tests check exact frozen source inventories, executable modes and
unchanged inherited instructions in generic and legacy layouts. Poisoned
knowledge tools demonstrate that source-only preparation skips execution;
knowledge generated resources and policy files are absent from the trial.
Tests also cover byte/mode mutations, rehashed invalid mode declarations,
knowledge-only input, patch/allowlist rejection, input tampering, and protected
destinations. Existing full-workspace/candidate and knowledge-only regression
coverage remains passing. SQLite ResourceWarnings persist in the full tool suite.
No Python 3.12 run, external runner isolation test, agent comparison, telemetry
or productivity result is claimed.

## Feature trials milestone

Validated 2026-12-02 in the feature worktree on Python 3.15.2. Before implementation,
the documented suites passed unchanged: 42 tool tests and 17 consolidation tests.
After focused policy and snapshot checks, the completion suites passed: 56 tool
tests and 17 consolidation tests. Existing unclosed-SQLite ResourceWarnings occur
in the tool suite; no new runtime failure was observed.

Commands:

```sh
python3 -m unittest discover -s tools -p 'test_context_features.py'
python3 -m unittest discover -s tools -p 'test_context_snapshot.py'
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
python3 tools/context_tooldocs.py
python3 tools/context_tooldocs.py --check
STRATUMKB_PROFILE=engineering python3 tools/context_index.py build
STRATUMKB_PROFILE=engineering python3 tools/context_index.py check
```

`test_context_features.py` covers full/off, strict parsing, layer precedence,
profile availability, inspection without an index, generic/domain/authoring
commands failing before missing-resource access, exact lookup without objective
matching, packets without catalog access, history exclusion, source-drift warnings
with history disabled and output budgets. Explicit domain API tests use absent
resources and null database handles under disabled policy. Mixed lexical tests
put excluded CVar/history hits ahead of an enabled document and use limit 1.

The real demo test freezes committed synthetic source/knowledge once and prepares
full/off arms with domain modules absent. Exact inventories differ only at
`knowledge/context/features.json`; every generated index/manifest/sidecar and
original source/knowledge byte identity matches. Snapshot tests establish repeated
preparation identity, custom overrides, inherited partial policy, separate
materialization accounting, policy tamper detection, reserved allowlist rejection,
existing candidate isolation/allowlists and legacy manifest verification.

No source-only implementation exists to combine with feature selection. Policies
have no environment override; preparation fixes profile/root selection with the
existing isolated checkout environment. Original evidence validation and builds
remain separate from assistance gating. Feature fixtures are synthetic correctness
evidence, not a relevance benchmark, runtime validation, private corpus replay or
an agent productivity result. Controls are cooperative; operator isolation and
direct-read logs remain necessary.
## Development workflow walkthrough

The documentation change passed the README demo regression within the 42-test tool suite and all 17 consolidation tests. Local Markdown links and heading fragments resolved. In a disposable external-source demo, an empty catalog missed “retry policy”, lexical search found the policy, and a generated reference pinned the documented 30-second cap. Focused validation passed for the observation and its linked capability. After publication a fresh CLI process retrieved both by objective and resolved the citation. Changing the cap to 20 seconds flagged the stale source. After rebuilding, the old observation still required review. A separate known-helper edit and check used direct source access. The colocated reference and engineering index were checked separately, and a bounded “packet budget” lookup located the output formatter. These exercises establish workflow behavior. The three-task transcript review in the evaluation guide remains prospective.
