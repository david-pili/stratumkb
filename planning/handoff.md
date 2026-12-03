# Implementation handoff

## State and entry point

M1 is complete. Generic indexing, authoring, catalog retrieval and snapshots run without domain runtime modules. The demo now copies six generic tools, including the shared feature-policy module. The independent [feature trials milestone](feature-trials/milestone.md) is complete. Resume with [M2](implementation.md#m2--establish-generic-workflow-acceptance) when authorized; do not repeat domain separation or demo initialization. Stop at each milestone's completion boundary.

Available functionality includes configured text/source indexing, FTS search, safe original reads, exact catalog lookup, title/alias objective matching, evidence-bearing authoring, history and bounded context. Docs-only workspaces need neither taxonomy nor external sources. The non-Unreal queue demo, committed knowledge/source snapshots and isolated trial preparation already work. Optional STALKER 2 adds cached CVars, namespace exploration, JMAP/UObject metadata, scoped objective routes and selected Lua literal references. Real game resources are not included.

## Feature trials

`tools/context_features.py` resolves schema-1 `context/features.json`, full/off
presets, layer precedence and profile availability. Index/author commands and
internal catalog/domain routes enforce switches; evidence checks, budgets and
administrative builds remain independent. History and CVar lexical hits are
filtered before limits. Generic packets with knowledge disabled avoid catalog
access. Explicit adapter APIs preserve their root-based calling convention while
enforcing policy; CLI/composite dispatch continues to enforce profile selection.

`context_snapshot.py prepare --features full|off|PATH` materializes policy and
records selection/digest/materialization separately from reviewed patches. The
policy path is reserved against candidate patches. Existing snapshot declarations
are inherited without an override; missing policy defaults full. No environment
policy override exists. Preparation checks feature-aware tool declarations and
rejects selected/off arms on pre-feature tool revisions without a reviewed patch.
Old manifests remain verifiable. Demos include the policy module without domain
modules. [Usage and trial methodology](../docs/features.md) describe cooperative
controls and operator responsibilities.

Validation: baseline 42 tool/17 consolidation tests; completion 56 tool/17
consolidation tests on Python 3.15.2. Focused policy/snapshot tests cover resource
gates, exact-only retrieval, history filtering, evidence drift/budgets, identical
real demo indexes across full/off arms, reproducibility, tampering, allowlists and
legacy manifests. [Detailed evidence](validation.md#feature-trials-milestone).
Existing SQLite ResourceWarnings remain. No private-corpus/runtime trial or agent
productivity measurement occurred. Source-only preparation, runners, telemetry,
scoring and resource hiding remain excluded. Next concrete task: review M2's
judged fixture objectives when separately authorized; stop here for this milestone.

## Contracts and locations

Read [architecture](../docs/architecture.md) only as needed, then the relevant [retrieval](../docs/retrieval.md), [knowledge](../docs/knowledge.md) or [artifact](../docs/artifacts.md) contract. The [adapter responsibility map](../docs/domain-adapters.md#current-responsibility-map) identifies residual coupling. Core entry points are `tools/context_index.py`, `context_paths.py`, `context_knowledge.py` and `context_author.py`. `context_stalker2.py` now owns CVar cache parsing/indexing, authoring preparation, capability validation and rendering, alongside its existing domain defaults/routes.

Shared code retains deliberate profile/path/CLI compatibility branches and recognizes the optional `cvars` field. Engineering rejects that field before cache/table access. Explicit and implicit STALKER selection, generated formats and schema version 1 remain supported. Local CVar checks now use index decoding and validate field shape before gathering names; unrelated bad cache rows remain outside selected-record checking.

Established constraints: original evidence stays authoritative; domains and mechanisms are independent; hashes, historical provenance, compatibility and observed behavior remain distinct. Preserve deterministic CLI operation, exact lookup, evidence promotion and non-destructive publication. No plugin framework is implied. Serialize text builds.

## Self-KB and function documentation

The colocated engineering KB is configured in `context/workspace.json`. All production tool functions, nested definitions, methods and classes now have source docstrings. `tools/context_tooldocs.py` uses AST parsing without importing inspected modules to generate the ignored `context/tooling-reference.md`: 166 definitions across 13 modules, with signatures, source locators and computed byte identities. `--check` verifies documentation coverage and exact reference freshness without writing. Generation is atomic and preserves prior output on failure; AST formatting may differ between Python versions.

Generate the reference before a fresh self-KB index build and after production tool changes. Then build/check the engineering index; check the reference separately before reuse. Neither index freshness nor static documentation establishes runtime behavior. [Self-KB usage](../docs/self-knowledge.md) includes regeneration, retrieval and snapshot-input requirements. The generator is not a demo runtime dependency. The self-KB work is now integrated with main's completed M1 domain separation.

Historical self-KB validation on Python 3.15.2/SQLite 3.54.1: 37 tool tests (including nine generator tests) and 17 consolidation tests passed. Existing modules match their prior ASTs after removing docstrings. Generated-reference and index freshness, purpose-based document search and original-source reads passed; [validation details](validation.md#self-kb-function-documentation). Existing SQLite ResourceWarnings remain; no private-corpus replay, Python 3.12 run or productivity comparison was performed. Next self-KB task: use the reference during a concrete investigation and preserve a worthwhile discovery; no authored research records were added for routine documentation facts.

The first authored self-KB finding is now `finding:feature-ablation-invariants`
(`context/knowledge/feature-ablation-invariants.json`), backed by pinned static
implementation/test evidence and a minimal taxonomy. Retrieve with
`goal 'compare feature arms'`. It separates cross-arm evidence identity from
within-result evidence integrity and states synthetic/static applicability limits.
The bare-input authoring regression now uses a temporary empty workspace rather
than assuming the project itself has no taxonomy. See `docs/self-knowledge.md`.

## Validation and limits

Combined integration validation: 42 tool tests and 17 consolidation tests passed. All 12 production modules inherited from main have identical executable ASTs after removing docstrings. The generated reference covers 166 definitions across 13 modules; reference freshness, engineering build/check, documentation search and original-source navigation passed. See [integration validation](validation.md#self-kb-and-m1-integration). M2 remains unstarted.

M1 validation before integration: 33 tool tests and 17 consolidation tests passed on Python 3.15.2. Generic tests prohibit domain imports and exercise docs-only/demo/authoring/packets/snapshots with domain modules absent. Synthetic STALKER comparison against pre-M1 commit `c95fbd0` matched all 40 command runs and published database/manifest/TSV hashes across versions and explicit/implicit selection. [Validation record](validation.md#m1-implementation-validation) provides scope and warnings. No private-corpus or runtime verification and no productivity measurement occurred.

Generic matching needs authored titles/aliases or lexical fallback. Metadata selection remains fixed to the three legacy JMAP captures and does not consume new consolidation destinations automatically. Specialized metadata/source routes still require their domain modules. Generation, generic adapters and telemetry are unimplemented. Existing SQLite resource warnings remain in the full tool suite. No blocker prevents M2's synthetic acceptance work.

## Smallest next task

For M2, review the current demo tests and documented agent walkthrough; establish independently judged unfamiliar, ambiguous and negative objectives before changing retrieval. Reuse M1's end-to-end coverage rather than duplicating it. Add only missing acceptance evidence, document lexical fallback and genuine gaps, and pin the baseline for later comparisons. M3 follows only after its gate. Other [roadmap](../TODO.md) options remain deferred.
