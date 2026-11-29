# Implementation handoff

## State and entry point

Documentation/planning is complete; production implementation has not started under this task. Baseline `5c93f5f` already supports generic engineering workspaces, so do not repeat domain independence or demo initialization from scratch. Resume only when implementation is authorized, beginning with [M1](implementation.md#m1--finish-explicit-domain-boundaries); stop at its completion boundary.

Available functionality includes configured text/source indexing, FTS search, safe original reads, exact catalog lookup, title/alias objective matching, evidence-bearing authoring, history and bounded context. Docs-only workspaces need neither taxonomy nor external sources. The non-Unreal queue demo, committed knowledge/source snapshots and isolated trial preparation already work. Optional STALKER 2 adds cached CVars, namespace exploration, JMAP/UObject metadata, scoped objective routes and selected Lua literal references. Real game resources are not included.

## Contracts and locations

Read [architecture](../docs/architecture.md) only as needed, then the relevant [retrieval](../docs/retrieval.md), [knowledge](../docs/knowledge.md) or [artifact](../docs/artifacts.md) contract. The [adapter responsibility map](../docs/domain-adapters.md#current-responsibility-map) identifies residual coupling. Core entry points are `tools/context_index.py`, `context_paths.py`, `context_knowledge.py` and `context_author.py`; domain defaults live in `context_stalker2.py` with domain operation modules alongside it.

Established constraints: original evidence stays authoritative; domains and mechanisms are independent; hashes, historical provenance, compatibility and observed behavior remain distinct. Preserve deterministic CLI operation, exact lookup, evidence promotion and non-destructive publication. No plugin framework is implied. Serialize text builds.

## Validation and limits

Latest local validation: 28 tool tests and 17 consolidation tests passed on Python 3.15.2; 41 CLI/example/snapshot checks passed, including all three documented JSON records. [Validation record](validation.md) provides scope and warnings. No private-corpus or runtime verification and no productivity measurement occurred.

Generic matching needs authored titles/aliases or lexical fallback. Metadata selection remains fixed to the three legacy JMAP captures and does not consume new consolidation destinations automatically. Shared code retains domain imports/CVar fields; generation, generic adapters and telemetry are unimplemented. No blocker prevents beginning synthetic M1 work.

## Smallest next task

Inspect `context_index.py`'s unconditional `context_stalker2.CVAR_CACHE` import and its generic execution path alongside `test_context_demo.py` and `test_context_paths.py`. Establish the minimal dependency separation and a regression proving generic operation without the domain module, within M1's full acceptance scope. Then address shared CVar validation deliberately, preserving optional profile behavior. M2 validates the existing generic workflow; M3 follows only after its gate. Other [roadmap](../TODO.md) options remain deferred.
