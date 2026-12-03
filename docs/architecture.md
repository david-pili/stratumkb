# Architecture

This is the technical contract for the current checkout. [GOAL](../GOAL.md) describes enduring intent; [implementation](../planning/implementation.md) schedules changes. Planned behavior below is not an available interface. Read only the contracts relevant to a task.

## Boundaries and components

StratumKB is a local, deterministic Python CLI and generated SQLite indexes. It needs no model, provider, service or inference during indexing and retrieval. Original source files, documentation, artifact manifests and authored JSON are authoritative; SQLite and TSV representations are disposable projections. It does not execute engineering experiments or prove runtime behavior.

| Responsibility | Implementation | Contract |
| --- | --- | --- |
| Workspace paths and profile selection | `src/stratumkb/context_paths.py` | [Configuration](#configuration-and-extension) |
| Text discovery, FTS5 chunks, publication and CLI | `src/stratumkb/context_index.py` | [Retrieval](retrieval.md) |
| Record schemas, references, matching and packets | `src/stratumkb/context_knowledge.py` | [Knowledge](knowledge.md) |
| Drafts, source pins and focused checks | `src/stratumkb/context_author.py` | [Authoring](knowledge.md#authoring-workflow) |
| Synthetic workspace and evaluation snapshots | `src/stratumkb/context_demo.py`, `src/stratumkb/context_snapshot.py` | [Evaluation](evaluation.md) |
| Optional corpus discovery and objective routes | `src/stratumkb/context_unreal_engine.py` | [Domain adapters](domain-adapters.md) |
| UE extraction, subsystem exploration and Lua references | `src/stratumkb/context_metadata.py`, `src/stratumkb/context_subsystem.py`, `src/stratumkb/context_research_routes.py`, `src/stratumkb/context_code_refs.py` | [Artifacts](artifacts.md), [retrieval](retrieval.md#optional-unreal-engine-operations) |
| Archive inventory, preservation and consolidation | `src/stratumkb/consolidate_game_metadata.py` | [Artifacts](artifacts.md) |

The generic CLI and demo run with the installed engineering package modules. Selecting the Unreal Engine profile enables additional commands and loads the domain modules.

## Authoritative inputs and representations

```mermaid
flowchart TD
    T["Configured documentation and source"] --> F["FTS5 text index"]
    R["Authored records and source pins"] --> K["Validated knowledge catalog"]
    C["Optional STALKER 2 captures"] --> M["Capture-specific metadata index"]
    F -->|"Lexical search"| CLI["Retrieval CLI"]
    K -->|"Exact IDs, objectives and packets"| CLI
    M -->|"Definition and instance lookup"| CLI
    CLI --> A["Inspect originals and investigate"]
    A -->|"Record evidence, conditions and open questions"| R
```

The installed `stratumkb` package supplies tools independently of all knowledge/source checkouts. A knowledge checkout contains configuration, selected local text and optionally `context/knowledge/*.json`. `context/workspace.json` selects generic text inputs. A separate source checkout is optional. The Unreal Engine profile adds local caches, UE4SS documentation, a mod checkout and an optional STALKER 2 capture corpus; these proprietary resources are not distributed here.

The text projection is `context/reference.sqlite3`, with `sources.json`, `docs-index.tsv`, `source-map.tsv`, and, for Unreal Engine, `cvar-prefixes.tsv`. Catalog JSON and citations participate in fingerprinting but are not automatically included in text FTS. Metadata uses a separate `metadata-current.json` pointer and immutable `metadata-<hash>/metadata.sqlite3` generations. Never manually edit these projections or their hashes.

Generated metadata describes definitions and captured instances. Authored records express scoped observations, hypotheses, experiments, findings and questions. Domains classify the engineering subject; mechanisms classify the means of implementation. Neither facet implies the other. Source declarations, literal references and object membership do not establish calls, dependencies, causality or behavioral correctness.

## Identity and evidence

- Text source identity is a logical workspace path plus SHA-256 of bytes. Line numbers are locators, not durable identity. `source/` decouples citations from physical checkout location.
- Authored record identity is a type-prefixed stable slug. The taxonomy has separate domain and mechanism IDs. Record fingerprints detect catalog changes.
- Metadata definition IDs use kind plus qualified path. Captured UObject and other instance-like IDs include source, capture and address (or line fallback). Database keys also retain capture and source, so equal names across captures remain separate variants. Duplicate property names retain occurrence distinctions.
- Build labels and executable hashes are provenance claims with evidence, not automatic compatibility guarantees. An address is meaningful only in its recorded capture. Recorded `target` and `build` can be unknown; `--target-build` compares literal strings, not binary compatibility.

Pinned citations preserve historical bytes independently of current-file freshness. A changed source can remain historical evidence, but cannot silently support a current claim. See [reference rules](knowledge.md#references-and-validity). Artifact generation identity, capture conditions and installed runtime behavior are distinct from source and entity identity.

## Retrieval and progressive disclosure

Use exact IDs or known paths first. Otherwise use authored objective matching, then bounded lexical source discovery, followed by original reads. The engineering profile has title/alias matching, not general semantic objective understanding. The optional profile adds explicit terminology routes, known CVar hierarchies and metadata leads. Follow candidates to evidence before implementing; a bounded packet can omit relevant records and cannot replace source contracts.

Retrieval checks selected evidence within budgets; it is not a whole-corpus freshness check. Metadata queries verify projection checksums and cheap file-stat drift, while explicit resolution rehashes originals. Text searches verify external source hits, but local indexed excerpts can be stale until `check`. [Retrieval](retrieval.md) defines the operation-specific guarantees.

## Construction and publication

Text `build` discovers and hashes inputs, validates the catalog, stages SQLite and TSVs, and replaces the database and sidecars before publishing the manifest last. SQLite stores the manifest hash. `check` detects mixed generations, profile changes, sidecar corruption and changed input sets/hashes. This is not an atomic multi-file transaction: interruption can require rebuild. There is no text builder lock; serialize builds and maintenance. A failed staged build preserves the preceding published files until replacement begins.

Metadata construction locks with `flock`, verifies originals before and after extraction, checks database integrity, and publishes an immutable generation before replacing its pointer. Deep `metadata-check` verifies original hashes, associations, logical projection, payloads and integrity. Consolidation independently stages and verifies a corpus and refuses destructive replacement. These are distinct publication paths, not interchangeable verification commands.

## Configuration and extension

`STRATUMKB_PROFILE` accepts `engineering` or `unreal-engine`. With no explicit profile, `UNREAL_ENGINE_MODS_ROOT` selects the optional profile only when `STRATUMKB_SOURCE_ROOT` is absent; otherwise engineering is the default. A lone obsolete `STALKER2_MODS_ROOT` reports migration guidance rather than silently selecting engineering. External roots must be absolute, existing and separate from the knowledge checkout. Paths reject traversal and resolved escapes. `projects/`, `profiles/` and `benchmarks/` resolve in the mod checkout only in Unreal mode. See the [migration and setup example](../examples/unreal-engine.md).

Generic config accepts exactly an `index_paths` list. Without it, discovery uses local `docs/` if present. Directory discovery filters supported suffixes and skips hidden entries, `node_modules` and `__pycache__`; explicit file paths are treated differently and must be chosen deliberately. Root configuration changes are fingerprinted. Discovery and citation suffix support differ: an indexable file is not necessarily a supported authored text citation.

A reusable adapter boundary, generic structured extractors and generation recipes are planned. Extend existing infrastructure only when a concrete second-domain or lifecycle requirement demonstrates value; do not infer a registry, plugin loader or orchestration engine from these documents.

## Persistent research and limitations

Retrieve prior research before investigating again. Preserve reusable mechanisms, controlled results, failed approaches and specific unresolved questions in [knowledge records](knowledge.md). Keep ordinary extractable facts in their sources. Stabilize sources, construct pins, validate selected records, then publish and check once. Keep trial findings isolated until evaluation finishes.

Engineering indexing, authoring, catalog queries and snapshots do not import or require domain runtime modules. The optional profile owns CVar cache parsing, index population, focused authoring preparation, capability validation and rendering. Shared paths, CLI dispatch and the capability schema retain explicit compatibility branches; they do not define a plugin API.

Current gaps include full rebuilds, no generic metadata adapter, limited objective matching, profile branching in shared paths and schemas, no runtime telemetry or artifact generator, no automatic source-version compatibility inference, and no proven agent productivity benefit. [Domain adapters](domain-adapters.md) inventories coupling; [evaluation](evaluation.md) separates implementation tests from usefulness measurements.

## Installed application boundary

`--knowledge-root PATH` overrides `STRATUMKB_KNOWLEDGE_ROOT`; workspace commands require one. CLI relative paths resolve from the invocation directory; the environment selection must be absolute. Neither current-directory discovery nor installation-relative data roots are supported. Roots and generated outputs must remain outside the installation environment. All mutable workspace/corpus state belongs to explicit operation contexts. One installation can serve multiple independent workspaces.
