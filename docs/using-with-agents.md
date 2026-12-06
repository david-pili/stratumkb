# Using StratumKB with agents

Use Stratum to find evidence for a development decision and leave useful research for the next person or agent. A known-file change can go straight to the original and its test.

## Set up once

For development of Stratum itself, use the repository's [colocated self-KB instructions](self-knowledge.md). For another project, keep the project source and its knowledge checkout separate. Use Git, Python 3.12 or newer and SQLite with FTS5.

1. Install Stratum in an external virtualenv as described in the README. Create a dedicated knowledge checkout containing project data only; do not copy tools or create a virtualenv there. Configure the actual project inputs in `context/workspace.json`. For example, use `{"index_paths":["source/src"]}` for a project with a tracked `src/` directory. Add local docs and external paths that exist and matter to the project. Review inherited configuration, records and artifacts before using them with another project.
2. Set the explicit knowledge root and environment below for each shell session, or pass `--knowledge-root PATH` (before or after the subcommand); commands may run from any directory. `source/` resolves in the external checkout. Other logical paths resolve in the knowledge checkout.
3. Build and check, search for a known project term, and use its locator to read the original. A text-only workspace can start without authored records. Add a minimal project taxonomy when the first worthwhile record needs one.

```sh
export STRATUMKB_KNOWLEDGE_ROOT=/absolute/path/to/knowledge
export STRATUMKB_PROFILE=engineering
export STRATUMKB_SOURCE_ROOT=/absolute/path/to/project
stratum build
stratum check
```

## Persistent instructions for the agent

Add this paragraph to the project's existing agent instructions, substituting the executable and actual data paths.

> Use STRATUM_EXECUTABLE with `STRATUMKB_KNOWLEDGE_ROOT=KNOWLEDGE_CHECKOUT` (or `--knowledge-root KNOWLEDGE_CHECKOUT` before or after the subcommand), `STRATUMKB_PROFILE=engineering` and `STRATUMKB_SOURCE_ROOT=PROJECT_CHECKOUT`. The executable belongs to an external virtualenv; the knowledge checkout contains project data. Inspect a known original directly. When you know only part of the behavior, check index freshness (`stratum check`, or `stratum check --exit-zero-on-stale` when you only need warnings) and use a bounded search (`--compact`, `--files-only`, `--path`) to find relevant contracts, contributors or tests. For previous investigations, retrieve the relevant history and follow citations (`show --full` when full source locators are needed). Verify behavior with the project’s own checks. Preserve reusable discoveries with their evidence and limitations, validate changed records with `stratum author check`, and publish once per coherent batch (`stratum build --changed` or `stratum build`, then `stratum check`). Routine local research and knowledge maintenance in this workspace are authorized. Follow the project’s knowledge instructions and Stratum’s agent workflow guide.

## Everyday use

| Decision | Action |
| --- | --- |
| Do I already know where the answer lives? | Inspect the original, make the change and run its relevant check. Use Git or the filesystem for live checkout state. |
| What else contributes to this behavior? | Before indexed reuse run `check` (or `check --exit-zero-on-stale` / `--warn-only` for non-blocking staleness output). Review and rebuild missing or stale inputs (`build --changed` for fast incremental updates, or `build`), then check again. Search with a few concrete terms (including dotted, colon, or `->` identifiers), `--kind doc` or `--kind source`, `--path PREFIX`, `--compact` or `--files-only`, and a small `--limit`. Inspect useful locators. |
| Has someone investigated this before? | Use `history`, `goal`, exact `show ID` (`--full` or `--max-bytes N` when truncated), or a bounded `context` packet. Check scope and citations. On a curated miss, try lexical search. An empty catalog can still have indexed documentation and code. |
| Does this mechanism work under the conditions that matter? | Inspect implementation and tests, then run a focused check or experiment. For domain-specific evidence use the applicable [artifact](artifacts.md) and [retrieval](retrieval.md) contracts. |
| Would the result change a future investigation? | Retrieve related records. Preserve a supported observation, scoped finding, failed approach or open question. Stabilize originals, generate references, validate selected records and publish once. Keep live behavior distinct from static evidence. |
| Can a later task rely on the record? | Follow its original locator and check applicability. If the source changed, review the claim before updating its pin or superseding it. |

## Try the workflow on the demo

**First task.** Find the documented delay cap for retries. Create the [README demo](../README.md#try-it), enter its knowledge checkout and set the profile and source root as shown there. The initial catalog contains a taxonomy and no research records.

```sh
stratum goal 'retry policy'
stratum search backoff --kind doc --limit 2
stratum read docs/retry-policy.md --line 1 --lines 10
stratum author ref docs/retry-policy.md '# Job retry policy'
```

The original policy specifies a 30-second cap. Preserve this as a static observation. Save the observation and linked capability from the [valid JSON examples](knowledge.md#valid-examples) at their indicated demo paths. Use the reference returned by the last command and include the observed cap in the evidence summary. The capability's “retry policy” alias gives the later task a way to discover it.

```sh
stratum author check
stratum build --changed
stratum check
```

**Second task.** From a fresh session, re-enter the same demo knowledge checkout (or run from any directory using `STRATUMKB_KNOWLEDGE_ROOT` or `--knowledge-root PATH` before or after the subcommand) and restore its profile and source root. Before adjusting the retry delay, find the previously documented limit. Start with the objective and follow the returned evidence to the policy.

```sh
stratum check
stratum goal 'retry policy'
stratum show capability:bounded-retries --full
stratum show evidence:retry-policy
stratum read docs/retry-policy.md --line 1 --lines 10
```

To exercise drift in the disposable demo, change the cap in its policy. Run the index check again and inspect its stale-input diagnostic. Review the original, rebuild/check, then inspect the evidence record for its historical pin warning. Decide whether to revise the observation or preserve it as historical before generating another reference. For the record fields and evidence rules, use the [authoring workflow](knowledge.md#authoring-workflow).
