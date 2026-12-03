# Implementation handoff

## State and entry point

Documentation/planning is complete; M1–M3 implementation has not started. The separately authorized self-KB/function-documentation work below is complete. Baseline `5c93f5f` already supports generic engineering workspaces, so do not repeat domain independence or demo initialization from scratch. Resume roadmap implementation only when authorized, beginning with [M1](implementation.md#m1--finish-explicit-domain-boundaries); stop at its completion boundary.

Available functionality includes configured text/source indexing, FTS search, safe original reads, exact catalog lookup, title/alias objective matching, evidence-bearing authoring, history and bounded context. Docs-only workspaces need neither taxonomy nor external sources. The non-Unreal queue demo, committed knowledge/source snapshots and isolated trial preparation already work. Optional STALKER 2 adds cached CVars, namespace exploration, JMAP/UObject metadata, scoped objective routes and selected Lua literal references. Real game resources are not included.

## Contracts and locations

Read [architecture](../docs/architecture.md) only as needed, then the relevant [retrieval](../docs/retrieval.md), [knowledge](../docs/knowledge.md) or [artifact](../docs/artifacts.md) contract. The [adapter responsibility map](../docs/domain-adapters.md#current-responsibility-map) identifies residual coupling. Core entry points are `tools/context_index.py`, `context_paths.py`, `context_knowledge.py` and `context_author.py`; domain defaults live in `context_stalker2.py` with domain operation modules alongside it.

Established constraints: original evidence stays authoritative; domains and mechanisms are independent; hashes, historical provenance, compatibility and observed behavior remain distinct. Preserve deterministic CLI operation, exact lookup, evidence promotion and non-destructive publication. No plugin framework is implied. Serialize text builds.

## Self-KB and function documentation

The colocated engineering KB is configured in `context/workspace.json`. All production tool functions, nested definitions, methods and classes now have source docstrings. `tools/context_tooldocs.py` uses AST parsing without importing inspected modules to generate the ignored `context/tooling-reference.md`: 158 definitions across 13 modules, with signatures, source locators and computed byte identities. `--check` verifies documentation coverage and exact reference freshness without writing. Generation is atomic and preserves prior output on failure; AST formatting may differ between Python versions.

Generate the reference before a fresh self-KB index build and after production tool changes. Then build/check the engineering index; check the reference separately before reuse. Neither index freshness nor static documentation establishes runtime behavior. [Self-KB usage](../docs/self-knowledge.md) includes regeneration, retrieval and snapshot-input requirements. The generator is not a demo runtime dependency; no domain adapter or roadmap milestone was implemented.

Validation on Python 3.15.2/SQLite 3.54.1: 37 tool tests (including nine generator tests) and 17 consolidation tests passed. Existing modules match their prior ASTs after removing docstrings. Generated-reference and index freshness, purpose-based document search and original-source reads passed; [validation details](validation.md#self-kb-function-documentation). Existing SQLite ResourceWarnings remain; no private-corpus replay, Python 3.12 run or productivity comparison was performed. Next self-KB task: use the reference during a concrete investigation and preserve a worthwhile discovery; no authored research records were added for routine documentation facts.

## Validation and limits

Earlier documentation validation: 28 tool tests and 17 consolidation tests passed on Python 3.15.2; 41 CLI/example/snapshot checks passed, including all three documented JSON records. [Validation record](validation.md) provides scope and warnings. Current self-KB validation is recorded above. No private-corpus or runtime verification and no productivity measurement occurred.

Generic matching needs authored titles/aliases or lexical fallback. Metadata selection remains fixed to the three legacy JMAP captures and does not consume new consolidation destinations automatically. Shared code retains domain imports/CVar fields; domain artifact generation, generic adapters and telemetry are unimplemented. No blocker prevents beginning synthetic M1 work.

## Smallest next task

Inspect `context_index.py`'s unconditional `context_stalker2.CVAR_CACHE` import and its generic execution path alongside `test_context_demo.py` and `test_context_paths.py`. Establish the minimal dependency separation and a regression proving generic operation without the domain module, within M1's full acceptance scope. Then address shared CVar validation deliberately, preserving optional profile behavior. M2 validates the existing generic workflow; M3 follows only after its gate. Other [roadmap](../TODO.md) options remain deferred.
