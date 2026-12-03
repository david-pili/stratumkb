# StratumKB

StratumKB is a local knowledge workbench for agentic engineering. Use it to connect project knowledge to source code and documentation, give agents bounded context for a task, and evaluate changes to retrieval against identical starting workspaces.

New here? Start with [Using StratumKB with agents](docs/using-with-agents.md) for one-time setup and persistent instructions that make retrieval and relevant knowledge maintenance part of the agent’s normal workflow.

For work on StratumKB itself, this checkout includes a [project knowledge base](docs/self-knowledge.md) indexing its documentation, implementation and tests.

## Try it

The demo uses a synthetic job queue and its retry policy. It requires Git, Python 3.12 or newer, and SQLite with FTS5 on Linux.

```sh
python3 tools/context_demo.py ./demo
cd demo/knowledge
export STRATUMKB_PROFILE=engineering
export STRATUMKB_SOURCE_ROOT="$(cd ../source && pwd -P)"
python3 tools/context_index.py check
python3 tools/context_index.py search retry_delay --kind source
python3 tools/context_index.py search backoff --kind doc
python3 tools/context_author.py ref source/src/retry.py 'def retry_delay'
```

Choose a new demo destination each time. The demo starts with committed inputs you can use to try the [snapshot evaluation workflow](docs/evaluation.md).

Generated demos contain only the generic indexing, knowledge, authoring, path and snapshot tools; they require no STALKER profile modules or game resources.

## Use your own project

Keep a knowledge checkout with the StratumKB tools, project docs, and authored records. Optionally connect a separate source checkout with `STRATUMKB_SOURCE_ROOT`. Paths prefixed with `source/` resolve inside that checkout, so citations survive relocation. Other paths resolve in the knowledge checkout.

- Start from the [demo taxonomy](fixtures/demo/knowledge/context/knowledge/taxonomy.json) and place your own at `context/knowledge/taxonomy.json`. Add evidence records alongside it. `context_author.py template` drafts a record, `ref` pins a source anchor, and `check` validates the result without publishing the index.
- Set `index_paths` in `context/workspace.json` to the directories or files you want searchable. For example, `{"index_paths": ["docs", "source/src", "source/README.md"]}` selects local docs and two paths in the source checkout. Without a config, the index searches the knowledge checkout's `docs/` if present. A knowledge-only workspace needs no source checkout.
- A documentation-only workspace needs no taxonomy or authored records. Add a taxonomy when you begin authoring structured knowledge records.
- Run `context_index.py build` and `context_index.py check` after changing the input files. Use `goal` to find authored records, `context` for a bounded packet, `search` for text and symbols, and `read` to inspect the cited lines. Run `--help` for the full command list.

For a domain-specific example, see the [optional STALKER 2 modding profile](examples/stalker2.md).

## Test

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

The CI tests use synthetic fixtures.

## Architecture

StratumKB combines deterministic information processing, structured knowledge representation and evidence-grounded retrieval to provide a persistent research environment for engineering agents.

Rather than relying on a model to repeatedly inspect source material, StratumKB extracts, organizes and indexes engineering resources so that agents can retrieve relevant information on demand.

```mermaid
flowchart TD
    A[Engineering Environment]

    A --> B[Artifact Generation and Collection]
    B --> C[Authoritative Source Corpus]

    C --> D[Extraction and Normalization]
    C --> E[Authored Research]

    D --> F[Structured Metadata]
    E --> G[Knowledge Catalog]

    F --> H[Retrieval Engine]
    G --> H
    C --> H

    H --> I[Agent Interface]
    I --> J[Research and Implementation]
    J --> K[Validation and Experimentation]
    K --> E
```

### Architectural Layers

| Layer | Responsibility |
| --- | --- |
| Artifact generation | Discover, generate and collect engineering resources through domain-specific tooling. |
| Source corpus | Preserve original artifacts, documentation, source code and provenance. |
| Extraction | Deterministically transform engineering artifacts into searchable structured metadata. |
| Knowledge | Represent capabilities, observations, hypotheses, experiments and findings. |
| Retrieval | Provide objective-oriented discovery, structured queries, lexical search and exact lookup. |
| Agent interface | Deliver bounded, task-specific context through a unified CLI. |
| Evaluation | Measure retrieval quality, engineering correctness and agent resource efficiency. |

### Generated Metadata and Authored Knowledge

StratumKB separates mechanically extractable information from interpreted engineering knowledge.

**Generated metadata** describes what exists within an engineering environment: symbols, interfaces, types, properties, configuration parameters, dependencies and artifact observations.

**Authored knowledge** describes what has been learned: implementation mechanisms, experimental findings, validated capabilities, unsuccessful approaches and unresolved questions.

Generated metadata is reproducible from authoritative sources. Authored knowledge accumulates through engineering investigations and remains explicitly linked to supporting evidence.

This separation allows large engineering datasets to remain searchable without requiring individual knowledge records for every extracted entity.

### Hybrid Retrieval

StratumKB combines complementary retrieval strategies:

- Exact identifier and structured metadata lookup.
- SQLite FTS5 full-text search and BM25 ranking.
- Domain and implementation-mechanism classification.
- Objective-oriented discovery.
- Hierarchical subsystem exploration.
- Source and evidence navigation.
- Bounded context generation.

Retrieval is deterministic and does not require embeddings, external inference services or a particular language model.

### Progressive Disclosure

Agents retrieve information incrementally rather than loading entire documents, datasets or project histories into context.

```mermaid
flowchart LR
    A[Objective] --> B[Discovery]
    B --> C[Candidate Interfaces]
    C --> D[Focused Context]
    D --> E[Original Evidence]
    E --> F[Implementation]
```

Each stage exposes sufficient information to guide the next decision. Agents can expand individual results, inspect supporting evidence or access original sources when additional detail is required.

Context consumption is treated as a measurable engineering constraint rather than solely a responsibility of the language model.

### Evidence and Provenance

StratumKB maintains explicit distinctions between:

- Static definitions and observed runtime behavior.
- Source identity and source freshness.
- Hypotheses and experimentally validated findings.
- Historical observations and current compatibility.
- Missing evidence and established negative results.

Original artifacts remain authoritative. Derived representations preserve source attribution, while knowledge records retain the conditions and limitations of their supporting evidence.

Content hashing, provenance manifests and deterministic index generation support reproducibility and integrity.

### Cumulative Research

Engineering investigations contribute reusable knowledge back into the system.

```mermaid
flowchart LR
    A[Discover] --> B[Investigate]
    B --> C[Implement]
    C --> D[Validate]
    D --> E[Preserve Knowledge]
    E --> A
```

Successful implementations, unsuccessful approaches and experimental observations become discoverable resources for subsequent agents.

Knowledge accumulates independently of individual model sessions without requiring corresponding growth in mandatory agent context.

### Domain Extensibility

The architecture is intended to separate reusable knowledge infrastructure from domain-specific engineering resources and discovery mechanisms.

Domain adapters may provide:

- Artifact generation and collection recipes.
- Format-specific metadata extraction.
- Domain terminology and classification.
- Structured relationship discovery.
- Implementation and investigation procedures.
- Domain-specific validation and evaluation.

Unreal Engine and UE4SS serve as the initial proving ground, using reflection metadata, runtime object dumps, generated SDKs, console variable inventories and existing mod implementations.

The underlying techniques are applicable to other engineering domains, including systems software, infrastructure, compilers and application development.

### Implementation

StratumKB uses Python and SQLite to provide a local, inspectable and reproducible research environment.

The current implementation includes deterministic indexing, structured knowledge records, Unreal Engine metadata extraction, subsystem discovery, knowledge-authoring utilities and reproducible evaluation infrastructure.

Generalized domain adapters, artifact generation and broader engineering workspace support remain active development areas.

The system remains independent of any particular AI model, provider or agent framework.

### Design Philosophy

StratumKB assigns deterministic work to conventional software and reserves model reasoning for problems that require interpretation, judgment and discovery.

The objective is not to maximize the amount of information available to an agent, but to maximize the usefulness of the information it receives.

**Make knowledge cumulative, not context.**

## Documentation and development

For implementation work, start with the compact [handoff](planning/handoff.md), then read the relevant [milestone](planning/implementation.md).

| Document | Responsibility |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Operational instructions |
| [GOAL.md](GOAL.md) | Enduring objectives and principles |
| [Roadmap](TODO.md) | High-level future directions |
| [Using with agents](docs/using-with-agents.md) | Setup and persistent instructions for autonomous research and knowledge maintenance |
| [Architecture](docs/architecture.md) | Components, identity, evidence and publication contracts |
| [Retrieval](docs/retrieval.md) | Supported operations, budgets and evidence navigation |
| [Knowledge](docs/knowledge.md) | Schemas, authoring and maintenance |
| [Artifacts](docs/artifacts.md) | Current consolidation/extraction and planned generation |
| [Feature policies](docs/features.md) | Cooperative capability switches and reproducible feature arms |
| [Evaluation](docs/evaluation.md) | Regression and isolated engineering comparisons |
| [Domain adapters](docs/domain-adapters.md) | Current coupling and extension boundaries |
| [Validation record](planning/validation.md) | Documentation checks and limitations |

Generic text/source workflows are available today. Structured UE metadata, subsystem exploration and specialized objective routes require the optional profile and its inputs. Generic adapter registration, artifact generation and model telemetry remain planned.

[MIT license](LICENSE)
