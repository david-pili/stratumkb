# Implementation plan

This is the implementation sequence; [handoff](handoff.md) is the resume point. M1 is complete; M2 has not started. The [roadmap](../TODO.md) records options, not a scheduled backlog.

## Baseline and priorities

Commit `5c93f5f` already supplies engineering profile input selection, optional external source checkout, docs-only operation, demo retry source/docs, authoring and isolated snapshot comparisons. Rebuilding these capabilities as a new domain-separation or demo milestone would duplicate completed work. [Architecture](../docs/architecture.md) and [adapter inventory](../docs/domain-adapters.md#current-responsibility-map) document current contracts.

M1 removed mandatory domain imports and delegated CVar behavior to the optional profile. Deliberate compatibility branches and the profile-gated CVar field remain. Other demonstrated gaps are no generic metadata configuration, fixed Lua allowlists and objective terminology, consolidation plans not accepted by the metadata selector, and no artifact generator. Generic objective discovery relies on authored title/alias matching and explicit lexical fallback; this is a limitation to evaluate, not authorization for semantic retrieval. README roadmap claims are high-level capability summaries; no generic plugin API, telemetry collector or end-to-end productivity result exists.

The immediate sequence is M1 → M2 → M3. Each milestone stops at its completion boundary and updates the handoff. Later entry gates may narrow scope based on evidence, but may not waive acceptance checks or silently claim planned capabilities.

## M1 — Finish explicit domain boundaries

**Status:** Complete, 2026-12-02. See [validation](validation.md#m1-implementation-validation) for executed evidence and limits. The requirements below retain the milestone's original acceptance contract; the later Unreal Engine profile rename supersedes the old profile and environment names.

**Objective and motivation:** Remove remaining mandatory STALKER 2 implementation assumptions from reusable text/source/knowledge workflows while preserving the optional profile. Functional corpus independence exists; code-level independence is incomplete.

**Prerequisites:** Read [configuration](../docs/architecture.md#configuration-and-extension), [adapter responsibility map](../docs/domain-adapters.md#current-responsibility-map), knowledge evidence rules and relevant existing tests. Record baseline test outcomes. No private game artifacts are required for synthetic validation.

**Scope:** Audit the dependency path from `context_index.py`/`context_author.py`; localize domain cache imports and CVar handling; make any needed domain behavior explicit using the smallest existing profile boundary. Decide how legacy path compatibility is retained based on present tests. Preserve exact lookup, record schema behavior and safe publication.

**Exclusions:** Plugin registry, generic extractor, new retrieval ranking, incremental indexing, capture generation, taxonomy redesign and unrelated game project changes.

**Deliverables:** Focused core/profile separation, updated contracts for changed boundaries, regression evidence and compact handoff. Do not predesign a third-party interface merely to remove an import.

**Acceptance criteria:** Engineering text indexing, docs-only mode, source citations, authoring, catalog retrieval, context and snapshots work without original mod environment variables/resources or domain-specific runtime modules on the exercised generic import path. Explicit `stalker2` and legacy environment selection preserve supported CVar/source behavior. Optional `cvars` records retain their strict domain validation; unsupported use in engineering produces a clear diagnostic rather than an accidental SQLite error. Source-path containment, freshness and evidence promotion remain intact.

**Validation:** Run focused profile/path/demo/author tests while editing, then both documented regression suites. Exercise a disposable docs-only workspace and the non-Unreal demo with legacy variables removed. Check dependency/import behavior directly, not only absence of corpus files. Compare STALKER 2 synthetic CLI output and schema behavior against baseline. Real corpus validation is conditional on its restoration; label it unavailable rather than blocking generic delivery.

**Completion boundary:** Generic runtime path has no mandatory original-domain behavior/dependency for these workflows, optional behavior is preserved by evidence, and docs/handoff report any residual deliberate compatibility branches. Stop before expanding discovery.

## M2 — Establish generic workflow acceptance

**Objective and motivation:** Turn the existing queue demo into a reproducible acceptance reference for ordinary engineering research. A synthetic retrieval demo exists; broad unfamiliar-objective usefulness and agent efficiency remain unproven.

**Prerequisites:** M1 complete. Reuse `fixtures/demo/`, `test_context_demo.py` and [evaluation isolation](../docs/evaluation.md); establish expected sources and held-out tasks before changing retrieval.

**Scope:** Verify source discovery, documentation search, evidence authoring, exact record lookup, history, bounded context and original navigation in a non-Unreal project. Extend existing fixtures/documentation only where coverage is missing. Include a docs-only workspace with no taxonomy and an authored workspace with independent domain/mechanism facets. Record no-result and ambiguity limits honestly.

**Exclusions:** Game artifacts, mandatory runtime captures, a second synthetic demo infrastructure, generic semantic intent engine, model-specific integration and productivity claims without telemetry.

**Deliverables:** One documented end-to-end acceptance procedure, representative judged objectives including held-out/negative cases, meaningful regression coverage for gaps, and a pinned baseline for later comparisons.

**Acceptance criteria:** A fresh operator can select source/doc inputs, retrieve useful original evidence from an unfamiliar objective using the documented lexical fallback, author and validate linked evidence/capability/question records, publish/check, produce a packet within budget, and navigate its citations. No game artifacts or mod checkout are required. Relocation, stale sources, missing evidence and no curated answer remain visible. Existing equivalent fixture coverage counts as evidence; do not duplicate tests merely to rename a milestone.

**Validation:** Execute the documented procedure in a new temporary workspace, independently check source expectations, inspect packet byte count and locators, and exercise negative controls. Run both regression suites. For any optional agent comparison, freeze equivalent knowledge/source and use separate agent environments; report missing telemetry. A manual deterministic workflow acceptance does not prove agent productivity.

**Completion boundary:** The complete generic workflow has reproducible evidence and a clear limit statement. Update handoff; use measured gaps to decide later retrieval work. Stop before artifact execution unless M3 is authorized.

## M3 — One artifact generation workflow

**Objective and motivation:** Establish the smallest useful generation lifecycle after the domain-independent foundation works, using a representative engineering resource with available prerequisites.

**Prerequisites:** M2 complete; identify an actual discovery gap and a locally available generator/input pair. Read [artifact lifecycle requirements](../docs/artifacts.md#planned-generation-direction). Choose and document one concrete resource (for example compiler-produced metadata) before designing interfaces. Missing game runtime is not grounds to invent a successful capture.

**Scope:** One inspectable recipe/procedure with declared inputs/outputs, generator identity, conditions, validation, provenance, non-destructive publication and regeneration triggers. Connect validated output to an existing text path or minimal format-specific extraction when necessary. Account explicitly for manual/runtime prerequisites where applicable.

**Exclusions:** General orchestration engine, scheduler, plugin framework, every UE4SS dump mode, cross-build compatibility inference and an extractor unrelated to the selected resource.

**Deliverables:** Reproducible recipe/example, original output/provenance contract, failure/restoration instructions, minimal implementation justified by the resource, tests and usage documentation.

**Acceptance criteria:** A fresh workspace generates the selected artifact from declared prerequisites; records generator/input identity and actual conditions; rejects malformed/incomplete output; preserves prior output and meaningful variants; and supports source-linked retrieval. A controlled input/generator change identifies a regeneration need. Failure/interruption cannot publish success or destroy a previous artifact. Generated metadata cannot promote itself to authored runtime findings.

**Validation:** Execute a clean generation, repeat or verify equivalence, exercise changed inputs and failed output, verify provenance hashes/original locators, and perform an end-to-end retrieval read. Run relevant existing regressions and domain-specific validation. Unavailable prerequisites block this milestone's runtime acceptance, not completed prior milestones.

**Completion boundary:** One useful lifecycle is proven with original evidence. Record which manual/runtime steps remain. Defer generalization until a second recipe demonstrates shared needs.

## Subsequent options and entry conditions

- Broader objective discovery/ranking: independently judged unfamiliar objectives show lexical/alias deficiencies; compare equivalent evidence states before adding a strategy.
- Configurable structured adapters: a second real format/domain demonstrates common contracts; preserve exact lookup and variant identity.
- Consolidation/extractor integration: new capture plans need metadata consumption; establish version/capture requirements and private-input availability first.
- Incremental maintenance/retention: measured rebuild cost or generation growth justifies complexity; preserve reproducibility and interruption safety.
- Runtime/bytecode/cross-build research: available artifacts and controlled experiments support a concrete engineering question.
- Telemetry, packaging and releases: repeated external use demonstrates requirements; model/provider independence and CLI inspectability remain constraints.

None of these options is scheduled by a roadmap checkbox. Do not expand an active milestone to include them without changed requirements.
