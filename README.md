# StratumKB

StratumKB is a local knowledge workbench for agentic engineering. Use it to connect project knowledge to source code and documentation, give agents bounded context for a task, and evaluate changes to retrieval against identical starting workspaces.

New here? Start with [Using StratumKB with agents](docs/using-with-agents.md) for one-time setup and persistent instructions that make retrieval and relevant knowledge maintenance part of the agent’s normal workflow.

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

Generic text/source workflows are available today. Structured UE metadata, subsystem exploration and specialized objective routes require the optional profile and its inputs. Generic adapter registration, artifact generation and model telemetry remain planned.

[MIT license](LICENSE)
