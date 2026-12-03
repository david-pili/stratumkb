# Domain adapters

An adapter supplies engineering-specific resources and behavior around a reusable core. The current implementation has two fixed profiles, `engineering` and `unreal-engine`; a stable third-party adapter API is **planned**, not implemented. There is no plugin loader, registration protocol or adapter package format.

## Current responsibility map

| Area | Reusable today | Configurable today | Remaining domain coupling |
| --- | --- | --- | --- |
| Paths | Safe workspace-relative resolution | `STRATUMKB_SOURCE_ROOT`, explicit profile | Legacy mod-root and directory conventions in `context_paths.py` |
| Text indexing | FTS5, chunks, manifests, sidecars | `context/workspace.json` `index_paths` | Explicit legacy source classification and command dispatch; cache loading/indexing delegates to the optional profile |
| Knowledge | Records, source pins, authoring and packets | Local taxonomy, aliases and records | Shared schema recognizes profile-gated `cvars`; cache preparation, validation and rendering live in `context_unreal_engine.py` |
| Source discovery | Generic selected paths and suffix filtering | External source checkout, local docs | `context_unreal_engine.py` hardcodes UE4SS paths, mod roots and selected Lua files |
| Extraction | Useful streaming/checksum/publication mechanisms | No generic extractor configuration | `context_metadata.py` fixes corpus, capture names, legacy build layout and UE formats |
| Retrieval/ranking | Exact record lookup, lexical search, title/alias matching | Limits, kinds, budgets, exclusions | `context_subsystem.py` namespaces/roles; `context_unreal_engine.py` concept routes; `context_research_routes.py` audio/UE cues |
| Implementation references | Original source navigation | Generic indexed paths | `context_code_refs.py` fixed UE path patterns, API names and Lua allowlist |
| Artifacts | Hashing, validation and safe staging mechanisms | Consolidation capture plan/destination | `consolidate_game_metadata.py` classifications, historical attribution and game labels |
| Demo/evaluation | Committed snapshots, isolated arms, allowlisted patches; demo contains only generic runtime modules | Optional source checkout, explicit originals | Snapshot supports legacy layout aliases |

The initial domain is Unreal Engine/UE4SS in STALKER 2. Its source defaults are engineering conveniences for that workspace, not general definitions of an engineering source tree. See [profile setup](../examples/unreal-engine.md), [artifact constraints](artifacts.md#structured-extraction) and [path selection](architecture.md#configuration-and-extension).

## Core and adapter responsibilities

The core should retain deterministic input selection, safe path handling, source identity, generic text indexing, evidence-bearing records, budgets, freshness and publication, CLI operation and evaluation isolation. It should not require a game install, domain cache, executable identity or runtime capture for ordinary source/document research.

Generic indexing, authoring, catalog retrieval and snapshot workflows run without the domain modules installed. Domain imports occur only after selecting the Unreal Engine profile. The shared capability schema retains the optional `cvars` field for compatibility, but engineering mode rejects it explicitly before cache or CVar-table access. This is a fixed profile boundary, not an extension API.

A domain adapter should own resource discovery defaults, terminology, classifications, format-specific extraction, specialized retrieval/ranking, artifact collection/generation instructions, and domain validation. Authored domain capabilities and investigation recipes should remain inspectable records/docs rather than mandatory inference or global startup instructions. Domain classification and implementation mechanism classification remain independent even when an adapter supplies taxonomy defaults.

Generation and collection extensions must retain [lifecycle evidence](artifacts.md#planned-generation-direction). Extraction consumes validated originals; research records supply interpretation. Runtime validation requirements such as thread context, API availability, loaded-object coverage and build identity belong to the applicable engineering domain, not to generic hash verification.

## Introducing a second domain

For text/source workflows, use the existing engineering profile first. Supply selected `index_paths`, supported text files, an optional separate source root and, if authoring records, a local taxonomy. The synthetic queue already demonstrates this without Unreal artifacts. No adapter implementation is required merely to search a Python project.

Before extending domain behavior:

1. Demonstrate a discovery or evidence gap with representative unfamiliar objectives, ambiguity and negative controls; retain baseline expectations before changing ranking.
2. Identify authoritative resource formats, availability and identity conditions. Establish a concrete extraction or generation need beyond generic text.
3. Keep domain naming, parsing and ranking local; reuse current schemas, source locators, budgets and verification where they fit. Document unsupported formats/versions rather than fabricating coverage.
4. Validate source/document retrieval, authored knowledge, context and evidence navigation in isolation from the original mod workspace. Preserve optional profile regression coverage.
5. Introduce the minimum shared interface only when the second implementation demonstrates the same requirement. Document its supported lifecycle and compatibility contract before calling it stable.

[M1](../planning/implementation.md#m1--finish-explicit-domain-boundaries) completed the generic runtime dependency separation. M2 is the next milestone for broader generic workflow acceptance. Additional extractors and generation are gated separately.
