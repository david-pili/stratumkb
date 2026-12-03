# Implementation handoff

## Source-only baseline milestone

Complete: `tools/context_snapshot.py prepare --source-only` retains only the
frozen separate source checkout (generic or legacy), preserves source instructions
and modes, skips all knowledge tools/index generation, and records baseline mode,
snapshot ID, retained inventory and omitted checkout. Inventory/verification
accept source-only trials only with the matching mode declaration; existing
schema-1 full-workspace manifests remain compatible. Atomic staging and
destination protections are reused; patches and allowlists are rejected.
No feature-selection interface exists.

`tools/test_context_snapshot.py` covers generic/legacy preparation, poisoned
knowledge tools and generated/policy inputs, instructions/modes, source mutation,
mode declarations, incompatible options, tampered snapshots and destination
protection. [Evaluation instructions](../docs/evaluation.md#compare-source-only-with-full-stratum)
describe matched arms and mandatory external isolation.
[Validation](validation.md#source-only-baseline) records the checks.

Limit: preparation establishes contents, not runner isolation or measured
productivity. No agent comparison was run; instruction rewriting, feature
switches, runner/telemetry/scoring remain excluded. Stop at this milestone.
Next concrete evaluation task: select a task and freeze its separate source and
knowledge checkouts, prepare both arms, and configure isolated external runners
with recorded setup prompts and independently defined outcome grading.
M2 remains separately subject to authorization.

## State and entry point

M1 is complete. Generic indexing, authoring, catalog retrieval and snapshots run without domain runtime modules. The demo now copies six generic tools, including the shared feature-policy module. The independent [feature trials milestone](feature-trials/milestone.md) is complete. Resume with [M2](implementation.md#m2--establish-generic-workflow-acceptance) when authorized; do not repeat domain separation or demo initialization. Stop at each milestone's completion boundary.

Available functionality includes configured text/source indexing, FTS search, safe original reads, exact catalog lookup, title/alias objective matching, evidence-bearing authoring, history and bounded context. Docs-only workspaces need neither taxonomy nor external sources. The non-Unreal queue demo, committed knowledge/source snapshots and isolated trial preparation already work. The optional Unreal Engine profile adds cached CVars, namespace exploration, JMAP/UObject metadata, scoped objective routes and selected Lua literal references, with STALKER 2 defaults. Real game resources are not included.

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

Read [architecture](../docs/architecture.md) only as needed, then the relevant [retrieval](../docs/retrieval.md), [knowledge](../docs/knowledge.md) or [artifact](../docs/artifacts.md) contract. The [adapter responsibility map](../docs/domain-adapters.md#current-responsibility-map) identifies residual coupling. Core entry points are `tools/context_index.py`, `context_paths.py`, `context_knowledge.py` and `context_author.py`. `context_unreal_engine.py` now owns CVar cache parsing/indexing, authoring preparation, capability validation and rendering, alongside its existing domain defaults/routes.

Shared code retains profile/path/CLI branches and recognizes the optional `cvars` field. Engineering rejects that field before cache/table access. Explicit and implicit Unreal Engine selection, generated formats and schema version 1 remain supported. The renamed profile and mod-root environment variable require migration and a text-index rebuild; [setup](../examples/unreal-engine.md) documents the break. Historical snapshot layouts and corpus identity remain intact. Local CVar checks validate field shape before gathering names; unrelated bad cache rows remain outside selected-record checking.

Established constraints: original evidence stays authoritative; domains and mechanisms are independent; hashes, historical provenance, compatibility and observed behavior remain distinct. Preserve deterministic CLI operation, exact lookup, evidence promotion and non-destructive publication. No plugin framework is implied. Serialize text builds.

## Self-KB and function documentation

The engineering self-KB indexes repository originals and an ignored function reference. Follow [self-KB setup](../docs/self-knowledge.md) for generation, freshness and snapshot inputs. The [agent workflow](../docs/using-with-agents.md) covers investigation, evidence capture and later reuse. For the next three development transcripts, follow the [evaluation procedure](../docs/evaluation.md#review-the-development-workflow).

The first authored self-KB finding is now `finding:feature-ablation-invariants`
(`context/knowledge/feature-ablation-invariants.json`), backed by pinned static
implementation/test evidence and a minimal taxonomy. Retrieve with
`goal 'compare feature arms'`. It separates cross-arm evidence identity from
within-result evidence integrity and states synthetic/static applicability limits.
The bare-input authoring regression now uses a temporary empty workspace rather
than assuming the project itself has no taxonomy. See `docs/self-knowledge.md`.

## Validation and limits

[Validation](validation.md#unreal-engine-profile-rename) records the rename checks; historical results retain their original scope. Generic discovery uses authored titles/aliases or lexical fallback. Real game resources and productivity measurements remain unavailable.

## Smallest next task

For M2, review the current demo tests and documented agent walkthrough; establish independently judged unfamiliar, ambiguous and negative objectives before changing retrieval. Reuse M1's end-to-end coverage rather than duplicating it. Add only missing acceptance evidence, document lexical fallback and genuine gaps, and pin the baseline for later comparisons. M3 follows only after its gate. Other [roadmap](../TODO.md) options remain deferred.
