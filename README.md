# StratumKB

StratumKB helps engineering agents find original evidence and reuse what earlier investigations learned. Its Python CLI runs locally. Indexing and retrieval are deterministic and require no model service.

## Architecture

```mermaid
flowchart LR
    S["Source, docs and captures"] --> I["Searchable text and metadata"]
    I --> A["Agent investigation"]
    K["Authored knowledge catalog"] -->|"Exact lookup or bounded context"| A
    A -->|"Preserve findings with evidence"| K
    A -->|"Follow citations"| S
```

An agent can search project text with SQLite FTS5 or look up prior research by ID, title or alias. A context packet fits selected records and source locators to a byte budget. For example, one investigation can record that the queue policy caps retry delays at 30 seconds. A later agent can retrieve that observation, open the cited policy and see when its contents have changed since the observation was recorded.

The [architecture guide](docs/architecture.md) describes the indexes, evidence checks and optional domain metadata. [Evaluation snapshots](docs/evaluation.md) let you compare retrieval changes against the same starting evidence.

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

Generated demos contain only the generic indexing, knowledge, authoring, path and snapshot tools; they require no Unreal profile modules or game resources.

## Choose your workflow

- **Use Stratum with another project.** Configure a knowledge checkout and give the agent its source root and research instructions. [Agent setup and worked example](docs/using-with-agents.md)
- **Develop Stratum itself.** This checkout indexes its own tools, tests, and documentation. Start with the [agent instructions](AGENTS.md) and [self-KB setup](docs/self-knowledge.md).
- **Inspect a technical contract.** The [documentation map](#documentation-and-development) lists the guides. The [Unreal Engine example](examples/unreal-engine.md) covers the optional domain profile.

## Test

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

The CI tests use synthetic fixtures.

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
| [Evaluation](docs/evaluation.md) | Regression and isolated engineering comparisons |
| [Domain adapters](docs/domain-adapters.md) | Current coupling and extension boundaries |
| [Validation record](planning/validation.md) | Documentation checks and limitations |

Generic text/source workflows are available today. Structured Unreal Engine metadata, subsystem exploration and specialized objective routes require the optional profile and its inputs. Generic adapter registration, artifact generation and model telemetry remain planned.

[MIT license](LICENSE)
