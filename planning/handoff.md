# Implementation handoff

## State and entry point

M1 is complete. Generic indexing, authoring, catalog retrieval and snapshots run without domain runtime modules. The demo now copies only five generic tools. Resume with [M2](implementation.md#m2--establish-generic-workflow-acceptance) when authorized; do not repeat domain separation or demo initialization. Stop at each milestone's completion boundary.

Available functionality includes configured text/source indexing, FTS search, safe original reads, exact catalog lookup, title/alias objective matching, evidence-bearing authoring, history and bounded context. Docs-only workspaces need neither taxonomy nor external sources. The non-Unreal queue demo, committed knowledge/source snapshots and isolated trial preparation already work. The optional Unreal Engine profile adds cached CVars, namespace exploration, JMAP/UObject metadata, scoped objective routes and selected Lua literal references, with STALKER 2 defaults. Real game resources are not included.

## Contracts and locations

Read [architecture](../docs/architecture.md) only as needed, then the relevant [retrieval](../docs/retrieval.md), [knowledge](../docs/knowledge.md) or [artifact](../docs/artifacts.md) contract. The [adapter responsibility map](../docs/domain-adapters.md#current-responsibility-map) identifies residual coupling. Core entry points are `tools/context_index.py`, `context_paths.py`, `context_knowledge.py` and `context_author.py`. `context_unreal_engine.py` now owns CVar cache parsing/indexing, authoring preparation, capability validation and rendering, alongside its existing domain defaults/routes.

Shared code retains profile/path/CLI branches and recognizes the optional `cvars` field. Engineering rejects that field before cache/table access. Explicit and implicit Unreal Engine selection, generated formats and schema version 1 remain supported. The renamed profile and mod-root environment variable require migration and a text-index rebuild; [setup](../examples/unreal-engine.md) documents the break. Historical snapshot layouts and corpus identity remain intact. Local CVar checks validate field shape before gathering names; unrelated bad cache rows remain outside selected-record checking.

Established constraints: original evidence stays authoritative; domains and mechanisms are independent; hashes, historical provenance, compatibility and observed behavior remain distinct. Preserve deterministic CLI operation, exact lookup, evidence promotion and non-destructive publication. No plugin framework is implied. Serialize text builds.

## Self-KB and function documentation

The engineering self-KB indexes repository originals and an ignored function reference. Follow [self-KB setup](../docs/self-knowledge.md) for generation, freshness and snapshot inputs. The [agent workflow](../docs/using-with-agents.md) covers investigation, evidence capture and later reuse. For the next three development transcripts, follow the [evaluation procedure](../docs/evaluation.md#review-the-development-workflow).

## Validation and limits

[Validation](validation.md#unreal-engine-profile-rename) records the rename checks; historical results retain their original scope. Generic discovery uses authored titles/aliases or lexical fallback. Real game resources and productivity measurements remain unavailable.

## Smallest next task

For M2, review the current demo tests and documented agent walkthrough; establish independently judged unfamiliar, ambiguous and negative objectives before changing retrieval. Reuse M1's end-to-end coverage rather than duplicating it. Add only missing acceptance evidence, document lexical fallback and genuine gaps, and pin the baseline for later comparisons. M3 follows only after its gate. Other [roadmap](../TODO.md) options remain deferred.
