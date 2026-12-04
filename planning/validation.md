# Validation record

## Structured CVar reference construction

Validated 2026-12-03 on Linux with Python 3.15.2. Built wheel/source distributions into `/tmp/stratum-cvar-dist`, installed the candidate wheel in the external `/tmp/stratum-schema-validation` environment and ran both documented suites. All 75 tool/package tests and 17 consolidation tests passed. Source-installation coverage used the existing offline backend wheelhouse. Existing SQLite ResourceWarnings remain non-failing.

Four focused authoring regressions exercise exact-name construction without an index, repeated name occurrences, BOM/CRLF and literal cell escapes, strict evidence-record compatibility, unpinned output, missing/wrong-case names, duplicate and malformed rows, nonunique printable fields, source mutation between selection and verification, profile/policy gates before cache access and invalid argument combinations. A cached CVar reference identifies static source evidence and establishes no runtime value or behavior.

The candidate and then operational installed commands both resolved `r.TSR.History.ScreenPercentage` against the STALKER knowledge checkout to `reference/cvars/cvar-cache.tsv:5899`, using its unique original help field. The verified original digest was `5f2b4d50290449ab95a2856bbf658bd8a800b578662fe7a3303c2cdf76ac605b`. This was a read-only source check. The tested wheel was installed normally into `~/.local/share/stratum/venv`, making both schema retrieval and structured CVar reference construction available. Historical distribution artifacts remain separate.

## Authoring schema retrieval

Validated 2026-12-03 on Linux with Python 3.15.2. Built wheel and source distributions using the local setuptools backend into `/tmp/stratum-schema-dist`, installed the wheel without dependencies into a fresh external `/tmp/stratum-schema-validation` virtualenv, and ran both documented suites with that interpreter. All 71 tool/package tests and 17 consolidation tests passed. Source installation checks used the existing local backend wheelhouse. Existing SQLite ResourceWarnings remain non-failing.

The new authoring regression exercises JSON output for all five types and taxonomy without an index, selected-definition isolation, unsupported kinds and the templates feature gate. Independently checked all six returned schemas against the Draft 2020-12 metaschema with the system jsonschema library and validated all nine existing taxonomy/research records against their selected schemas. This library is a validation aid and adds no runtime dependency. The complete reference also passed representative positive cases and required-field, unknown-field, negative-control, text, version, duplicate-facet and hash rejection checks. Runtime-only evidence, path and relationship checks retain their existing authority.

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

## External virtualenv installation

2026-12-02, Linux, Python 3.15.2. Built wheel and source distribution with setuptools through `python -m build --no-isolation`. Installed the wheel normally into `~/.local/share/stratum/venv`; it has no editable/source-checkout dependency. Package metadata requires Python >=3.12 and no runtime dependencies.

Artifacts (ignored `dist/`):

- `stratumkb-0.1.0-py3-none-any.whl`: SHA-256 `1a858c93c47adc3b12ad295c5e5145b7ed4136c141fb94b3d081ba7d7e94d9d8`.
- `stratumkb-0.1.0.tar.gz`: SHA-256 `15b0eff6168df05866cdfccd4015f4b24d3f5878daefeb2d0e376eb12f0fa8dd`.

Validation passed:

- 70 tests from `python -m unittest discover -s tools -p 'test_*.py'`, run with the external installed interpreter. Set `STRATUM_TEST_WHEEL`, `STRATUM_TEST_SDIST`, and `STRATUM_TEST_BUILD_WHEELS` to absolute artifact/wheelhouse paths. CI builds these artifacts and downloads build-backend wheels before the offline checks.
- 17 independent consolidation tests from `python -m unittest discover -s tests -p 'test_*.py'`.
- 29 STALKER-specific tests through the same external interpreter, with `STRATUMKB_PROFILE=unreal-engine` and its absolute mod root. Shared upstream regressions run in Stratum; no copied runtime tools remain in the STALKER data checkout.
- Fresh wheel and source-distribution environments run outside the development checkout. Source installation uses a local backend wheelhouse with `--no-index`; runtime/trial wheel installs use `--no-index --no-deps`. A Python audit hook makes the development checkout unavailable during installed build/check/search. Installed package files are made unwritable and their bytes remain unchanged.
- Explicit/implicit profile behavior, generic import boundaries, root selection/precedence/relative paths, missing roots, spaces, installation overlap, symlink escapes and two independent knowledge workspaces. Demo/snapshot outputs inside the installation are rejected.
- Wheel identity/tampering, an explicitly selected 0.1.1 candidate fixture wheel, fresh external trial environments with working final console entry points, policy-only arms with identical indexed evidence, cleanup following a real index-build failure, and rejection of overlapping environment roots.
- Historical schema-1 replay (old/current profile selection and feature-policy behavior) and schema-2 source-only trials preserving instructions and modes without a toolchain, index or environment. Unexpected schema-2 top-level files are rejected.
- STALKER evaluation helper command-routing and explicit-output argument checks pass without writing archived captures. Current M6/M7/subsystem capture scripts require `--output PATH`; evaluation writers reject existing result files.
- Installed STALKER lookup/exploration, curated research/history/context budgets, metadata search and production Lua routes. The index keeps 501 source inputs; full metadata verification keeps 780,082 records and projection hash `9c2efac728a534f69f1b5adeb1ff368db16ac991f57502c628400f9bb17cedfd`.

Self-KB feature-ablation source/test citations were reviewed, moved where necessary, and regenerated with `stratum author ref`; two records/four references pass local authoring validation. Original a6971db mechanism provenance remains explicit. STALKER authored JSON records and historical captures were not rewritten. Package/code reference generation and final index checks are required after changing production sources.

Limits: remote CI/Python 3.12 was configured but not executed locally. Existing SQLite ResourceWarnings remain. External virtualenvs are disposable and not copied or inventoried as project evidence; snapshot verification checks the captured artifact/workspace, not ongoing runner isolation. No game runtime, model productivity comparison, corpus hardening, directory relocation, or published package release was performed.

## Final freeze review

2026-12-02. Implementation frozen: 53 package/test/helper/configuration/artifact files were fingerprinted before review and remained byte-identical after focused checks. No implementation, packaging, or evaluation-script changes were made during this review.

Reviewed all five evaluation writers (M4, metadata/M5, M6, M7, subsystem). Guards run after argument parsing and before evaluation work; outputs are explicitly supplied rather than defaulting to historical capture paths. Twenty targeted subprocess checks passed: each writer rejects an existing file, directory, symlink to an existing capture, and missing output arguments. Existing bytes, links, and directories were preserved; archived fixtures, research, and STALKER authored JSON records remain unchanged in Git. These are preflight existence safeguards, not atomic publication guarantees for concurrent writers choosing the same new path.

Final wheel/source-distribution hashes match the artifact identities recorded above. Installed package bytes and normal-install wheel provenance match the reviewed package sources and artifact. The external installation remains `~/.local/share/stratum/venv`; no project-local virtualenv or STALKER vendored runtime was found. The structured metadata pointer retains the previously fully verified 780,082-record projection identity; the unaffected full corpus check was not repeated.

Previous 70 package/tool, 17 consolidation, 29 STALKER, and seven final-artifact checks were retained without rerunning their unaffected suites. Final ordinary-index checks cover 57 Stratum self-KB and 501 STALKER inputs, with the tooling reference checked separately. Only the self-index is refreshed after recording this review, because its indexed validation/handoff documentation changed.

## Catalog query freshness wording

The shared catalog notice now describes the query's skipped full input scan and points to `stratum check` for membership/hash verification. Retrieval documentation distinguishes point-in-time checks from query checks without adding state or reads.

Disposable copied engineering workspace acceptance used separate CLI processes: build/check followed by show, goal, history, a goal miss and a minimum 256-byte context packet. All emitted the shared notice; UTF-8 counts including final newlines stayed within limits (minimum packet: 138 bytes). Editing the selected cited `src/stratumkb/context_knowledge.py` produced `Source changed`; editing unrelated `docs/retrieval.md` after a fresh build/check retained the query-scope notice and the next check reported that stale path. Temporary reproduction and logs: `/tmp/verify-freshness.py`, `/tmp/stratum-freshness-acceptance.log`.

Validation passed: 75 tool/package tests against the candidate wheel/source distribution with the local build wheelhouse, and 17 consolidation tests. Tooling reference generation and independent freshness check passed. Final engineering build/check verified 67 source hashes. Existing SQLite ResourceWarnings were non-failing. Initial isolated build failed fetching dependencies; the successful build used `--no-isolation` with available local dependencies.

## Direct evidence source expansion

Implemented the [accepted increment](evidence-source-expansion.md) on 2026-12-03.
Production dispatch is in `context_index.main` and `context_knowledge.query`;
`SourceCheck` retains the verified buffers used by `source_passage` and
`expand_sources`. `context_passages` supplies the domain-independent conservative
Lua boundary recognizer. Regression coverage is in `tools/test_context_expansion.py`
and `tools/test_context_passages.py`.

Before implementation, `/tmp/stratum-expansion-baseline` captured a disposable
engineering workspace with five pinned references, two anchors in one Lua file,
a conditional/callback function at lines 104–125 in position four, and prose.
Its `expected.json` stores source identities/ranges; `ordinary-show.txt` stores
the operational CLI baseline. That installation still used the older coverage
wording. A separate comparison against the pre-change Git HEAD package confirms
ordinary show is byte-for-byte unchanged by this increment
(`head-ordinary-show.txt`). The fixture is synthetic; it measures no runtime
behavior or productivity.

The real baseline and final acceptance used the STALKER knowledge root
`/var/home/dpilibosian/Projects/stratum/stalker2-knowledge`, the Unreal Engine
profile, and `UNREAL_ENGINE_MODS_ROOT=/var/home/dpilibosian/Projects/stalker2-mods`:

```sh
stratum --knowledge-root "$STALKER_KNOWLEDGE" check
stratum --knowledge-root "$STALKER_KNOWLEDGE" show evidence:fsr-cvar-write-path
stratum --knowledge-root "$STALKER_KNOWLEDGE" read projects/FSRControlPanel/source/FSRControlPanel/Scripts/engine.lua --line 104 --lines 22
stratum --knowledge-root "$STALKER_KNOWLEDGE" show evidence:fsr-cvar-write-path --sources --budget 6000
stratum --knowledge-root "$STALKER_KNOWLEDGE" show evidence:fsr-cvar-write-path --source 4 --budget 6000
```

All 521 input hashes verified before using the real catalog. Every authored pin
matched its original before acceptance. The engine original's SHA-256 remains
`cc529e15bbadc9904df794a9ae8f0294ce00abe16647c5911db2ecdbfb0eee0b`;
the two main.lua pins share
`eec90a5018d99647d0d809fa64f07318bfcd23cc36593d29d787021c511264ff`.
The installed candidate returned every numbered line of the existing 22-line
read, including line 124's final return and line 125's closing token. All-sources
stdout was 5,997 bytes; source 4 was 1,936 bytes and contained no other passages
or repeated summary. Authored record, all five originals, database and input
manifest hashes were unchanged afterward. Detailed temporary output and pin
identities are in `/tmp/stratum-expansion-real-acceptance.json` and the baseline
directory; reproducible behavior lives in the regression fixtures.

The first equal-share allocator let an earlier large function consume the
remaining bytes and clipped source 4. The final allocator caps initial previews,
then prefers complete supported units in increasing additional byte cost before
spending leftovers. It remains deterministic and gives every selected reference
a preview opportunity. Lua recognition is conservative lexical/block inspection,
not full syntax validation; uncertain state, unsupported declarations and other
file types use labeled anchor windows. Long lines and locators can still need
focused selection or numbered read. This does not implement helper traversal,
additional language parsers, claim grading, M2 or runtime measurement.

Final validation: 88 tool/package tests passed using the fresh external wheel
installation, with `STRATUM_TEST_WHEEL`, `STRATUM_TEST_SDIST` and
`STRATUM_TEST_BUILD_WHEELS=/tmp/stratum-build-wheels` selecting candidate artifacts.
All 17 consolidation tests passed; that suite was reused after changes confined
to retrieval. Existing non-failing SQLite ResourceWarnings remain. Installed
regressions exercise default/minimum/maximum budgets, multibyte long lines and
paths, executed source selectors, matching/current/historical pins, missing and
unreadable files, missing/duplicate (including overlapping) anchors, containment,
aggregate read allowance, selected-only reads, per-path buffer reuse, disabled
features, unchanged inventories and domain-import guards. The Lua tests cover
nested callbacks/blocks, quoted/comment/long-bracket keywords, declarations
inside long literals and uncertain closures. Full logs are temporarily retained
as `/tmp/stratum-expansion-tools-final.log` and
`/tmp/stratum-expansion-consolidation.log`.

The candidate generated and separately checked the tooling reference, then
published one coherent self-index build and passed `check`. No operational
installation, source pin, game runtime or corpus artifact was changed.


### Output refinement and operational installation

On 2026-12-04, installed the refined wheel from
`/tmp/stratum-expansion-refined-dist/stratumkb-0.1.0-py3-none-any.whl` into the
operational `~/.local/share/stratum/venv` after all 89 tool/package tests passed.
All installed production Python files match the checkout byte for byte.
Ordinary show remains byte-identical to the preceding commit. The unaffected
17-test consolidation result was reused.

The real source-4 case at a 1,000-byte budget returns 997 bytes and identifies
`Resolved unit: Lua function, lines 104–125` followed by
`Displayed passage incomplete.` It offers the copyable command
`stratum show evidence:fsr-cvar-write-path --source 4 --budget 16384`, replacing
the broad 200-line read fallback. Regression coverage executes that focused
continuation and checks complete output, budget bounds and help text. Show help
now describes `--source` as a 1-based reference index and documents UTF-8 byte
units, the 256–16384 limits and the 2500 default.

Operational installed-CLI acceptance again matches every line of the existing
22-line read: all-sources output is 5,997 bytes and source 4 is 1,945 bytes.
The authored record, five originals, database and manifest remain unchanged.
The tooling reference was regenerated and separately checked, followed by a
coherent self-index build/check. The regression log is
`/tmp/stratum-expansion-refined-tests.log`.
