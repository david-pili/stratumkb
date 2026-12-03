# StratumKB
*Persistent knowledge and bounded context for agentic engineering.*

This project grew out of several workflow challenges and inefficiencies I've encountered during agentic coding tasks.

Agents would typically begin a task by searching project documentation and source material using relatively coarse retrieval tools. Although they would often find the appropriate starting point, they would gather large volumes of unstructured text in the process, consuming context with unnecessary or redundant information.

New sessions working on the same task would frequently repeat much of this discovery work. Handoff documents helped maintain continuity, but were imperfect, often verbose, and introduced their own context overhead.

When an agent completed a task much of the knowledge acquired during the session was not systematically retained for future use. Persistent agent instructions could help address this, but suffered from similar limitations. As accumulated information grew so did the context required to make use of it.

I started this project with three broad goals:

1. Enable agents to build upon previous research rather than repeatedly rediscover it.
2. Reduce the volume of unstructured and redundant information agents consume during research.
3. Persist knowledge across sessions without a corresponding increase in context requirements.

During the initial proof of concept Codex proposed a fourth goal that I've since incorporated into the project.

4. Preserve the evidence, uncertainty, and applicability of acquired knowledge so that agents can reliably build upon it.

**StratumKB is a local knowledge workbench for agentic engineering designed around these goals.**

It makes knowledge a persistent property of the engineering environment rather than a transient property of an agent's context.

The underlying philosophy is that agent effectiveness need not scale solely with model size or reasoning capabilities. By reducing the work required of the model, we can enable agents to accomplish more with the capabilities they already have.
## Architecture

StratumKB separates information processing, knowledge representation, and retrieval from the reasoning performed by the agent. It is built around several complementary mechanisms:

- **Deterministic information processing** — Source material, documentation, and engineering artifacts are processed into searchable text and structured metadata using conventional software rather than model inference.
- **Structured knowledge representation** — Research findings, capabilities, hypotheses, experiments, and implementation guidance are maintained as structured records, independently of any particular agent or session.
- **Hybrid retrieval** — Agents access information through full-text search, exact identifier lookup, structured queries, and goal-oriented discovery.
- **Progressive disclosure** — Information is retrieved at increasing levels of detail as needed. Bounded context packets allow agents to acquire relevant knowledge without ingesting entire documents or research histories.
- **Evidence and provenance** — Knowledge records retain references to supporting source material, validation conditions, and uncertainty. Source freshness checks allow agents to identify when underlying evidence has changed.
- **Cumulative knowledge acquisition** — Agents can preserve discoveries, validated findings, and unsuccessful approaches as reusable knowledge for subsequent investigations.

The underlying infrastructure uses Python, SQLite, and FTS5 without requiring embeddings, model inference, or external retrieval services.

The architecture is designed to allow the knowledge corpus to grow independently of the context required to use it. Agents remain responsible for reasoning, investigation, and implementation, while StratumKB handles much of the repetitive work involved in acquiring, organizing, and retrieving information.

See the [architecture guide](docs/architecture.md) for implementation details and [evaluation snapshots](docs/evaluation.md) for retrieval evaluations and regression testing.

## Evaluation and current focus

While StratumKB has undergone functional testing and preliminary retrieval evaluations, its effectiveness in real-world agentic engineering workflows has yet to be rigorously quantified.

The current focus of the project is establishing a reproducible evaluation methodology across three areas:

- **Retrieval quality** — The relevance and accuracy of information retrieved during engineering tasks.
- **Cost efficiency** — Reductions in the overall cost of completing engineering tasks, accounting for both model usage and the overhead introduced by StratumKB.
- **Agent performance** — Improvements in task completion and implementation quality across models of varying capabilities.

Of particular interest is whether a smaller model equipped with StratumKB can perform engineering tasks that would otherwise require a more capable model.

The long-term objective is to establish empirically how much agent effectiveness can be improved through better engineering infrastructure rather than increased model capacity alone.

Existing evaluation methods and preliminary results are documented in [Evaluation](docs/evaluation.md).

## Install

Install into a dedicated virtualenv outside project and knowledge directories. Use Python 3.12 or newer, SQLite with FTS5, and Git for demos/snapshots. Install from a local Stratum source checkout or a built wheel; no PyPI release is required.

```sh
python3 -m venv ~/.local/share/stratum/venv
~/.local/share/stratum/venv/bin/python -m pip install /absolute/path/to/stratumkb
export PATH="$HOME/.local/share/stratum/venv/bin:$PATH"
```

Use normal installation for project work. Editable installation is reserved for Stratum development. Keep all project data outside the environment. `stratum --version` reports the installed version; `python -m stratumkb` provides the same CLI with the selected interpreter.

## Try it

The demo uses a synthetic job queue and its retry policy. It requires Git, Python 3.12 or newer, and SQLite with FTS5 on Linux.

```sh
stratum demo ./demo
cd demo/knowledge
export STRATUMKB_PROFILE=engineering
export STRATUMKB_KNOWLEDGE_ROOT="$(pwd -P)"
export STRATUMKB_SOURCE_ROOT="$(cd ../source && pwd -P)"
stratum check
stratum search retry_delay --kind source
stratum search backoff --kind doc
stratum author ref source/src/retry.py 'def retry_delay'
```

Choose a new demo destination each time. The demo starts with committed inputs you can use to try the [snapshot evaluation workflow](docs/evaluation.md).

Generated demos contain source and knowledge data only. They use the installed application and require no game resources. The knowledge root is always explicit: use `--knowledge-root PATH` or the absolute `STRATUMKB_KNOWLEDGE_ROOT` environment variable. CLI selection takes precedence; no root is inferred from the current directory or installation.

## Choose your workflow

- **Use Stratum with another project.** Configure a knowledge checkout and give the agent its source root and research instructions. [Agent setup and worked example](docs/using-with-agents.md)
- **Develop Stratum itself.** This checkout indexes its own tools, tests, and documentation. Start with the [agent instructions](AGENTS.md) and [self-KB setup](docs/self-knowledge.md).
- **Inspect a technical contract.** The [documentation map](#documentation-and-development) lists the guides. The [Unreal Engine example](examples/unreal-engine.md) covers the optional domain profile.

## Test

From the development checkout, build and test in a fresh external virtualenv:

```sh
export STRATUM_TEST_ROOT="$(mktemp -d /tmp/stratum-tests.XXXXXX)"
python3 -m venv "$STRATUM_TEST_ROOT/venv"
. "$STRATUM_TEST_ROOT/venv/bin/activate"
python -m pip install build setuptools wheel
python -m build
export STRATUM_TEST_WHEEL="$(pwd -P)/$(find dist -name '*.whl' -print -quit)"
export STRATUM_TEST_SDIST="$(pwd -P)/$(find dist -name '*.tar.gz' -print -quit)"
export STRATUM_TEST_BUILD_WHEELS="$STRATUM_TEST_ROOT/build-wheels"
python -m pip download --only-binary=:all: --dest "$STRATUM_TEST_BUILD_WHEELS" setuptools wheel packaging
python -m pip install --no-index --no-deps "$STRATUM_TEST_WHEEL"
python -m unittest discover -s tools -p 'test_*.py'
python -m unittest discover -s tests -p 'test_*.py'
```

The CI tests use synthetic fixtures. Installation checks exercise wheel and source distributions outside the checkout; source-distribution and trial installs use the local wheelhouse or captured wheel without network access.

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

Generic text/source workflows are available today. Structured Unreal Engine metadata, subsystem exploration and specialized objective routes require the optional profile and its inputs. Generic adapter registration, artifact generation and model telemetry remain planned.

[MIT license](LICENSE)
