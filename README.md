# StratumKB

StratumKB is a local knowledge workbench for agentic engineering. Use it to connect project knowledge to source code and documentation, give agents bounded context for a task, and evaluate changes to retrieval against identical starting workspaces.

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
- Run `context_index.py build` and `context_index.py check` after changing the input files. Use `goal` to find authored records, `context` for a bounded packet, `search` for text and symbols, and `read` to inspect the cited lines. Run `--help` for the full command list.

For a domain-specific example, see the [optional STALKER 2 modding profile](examples/stalker2.md).

## Test

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

The CI tests use synthetic fixtures. 

# StratumKB — Roadmap

StratumKB aims to reduce the cost of acquiring, retrieving and applying engineering knowledge through deterministic tooling, structured discovery and persistent, evidence-grounded research.

## Core Infrastructure

- [ ] Separate domain-independent infrastructure from domain-specific adapters.
- [ ] Establish stable configuration, schema and extension interfaces.
- [ ] Provide a unified CLI and reproducible workspace initialization.
- [ ] Support incremental indexing, maintenance and knowledge portability.

## Engineering Artifact Generation

- [ ] Develop a framework for discovering, generating and collecting research artifacts from engineering projects.
- [ ] Define extensible generation recipes with prerequisites, inputs, outputs and validation.
- [ ] Support automated, manual and runtime-dependent artifact generation.
- [ ] Preserve provenance, build identity, artifact variants and reproducibility.
- [ ] Use UE4SS reflection dumps, object dumps, SDKs and runtime captures as the initial implementation.
- [ ] Extend to compiler metadata, symbol tables, dependency graphs, API definitions and other engineering resources.

## Knowledge and Discovery

- [ ] Expand structured metadata extraction and relationship discovery.
- [ ] Improve objective-oriented and hierarchical subsystem exploration.
- [ ] Connect engineering interfaces, source code, documentation and accumulated research.
- [ ] Support reusable implementation patterns and investigation procedures.
- [ ] Simplify knowledge authoring, validation and maintenance.

## Behavioral Research

- [ ] Integrate runtime observations and execution traces with static metadata.
- [ ] Support targeted diagnostic generation and controlled experimentation.
- [ ] Investigate program behavior through bytecode and static analysis.
- [ ] Support cross-build comparison and implementation compatibility analysis.

## Agent Efficiency

- [ ] Improve progressive disclosure and task-specific context generation.
- [ ] Reduce redundant tool calls, source inspection and repeated investigation.
- [ ] Establish efficient, persistent research and implementation workflows.
- [ ] Maintain independence from specific models, providers and agent frameworks.

## Evaluation

- [ ] Establish reproducible engineering and retrieval benchmarks.
- [ ] Measure agent context consumption, tool usage and execution efficiency.
- [ ] Evaluate end-to-end implementation quality and correctness.
- [ ] Use observed research deficiencies to drive further development.

## Domain Expansion

- [ ] Mature the Unreal Engine and UE4SS domain implementation.
- [ ] Document domain adapter development and artifact generation workflows.
- [ ] Validate the architecture against additional engineering domains.

## Distribution

- [ ] Establish package, testing and release infrastructure.
- [ ] Provide developer documentation and example projects.
- [ ] Separate distributable infrastructure from proprietary research artifacts.

## Guiding Principles

- Move deterministic work outside the language model.
- Make knowledge cumulative, not context.
- Preserve original evidence and distinguish discovery from validation.
- Optimize total engineering cost rather than isolated metrics.
- Introduce complexity only when demonstrated requirements justify it.

**Every investigation should make the next investigation cheaper.**

[MIT license](LICENSE)
