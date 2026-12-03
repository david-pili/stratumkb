# Evaluate a knowledge-tool change

Compare two fresh agent sessions on the same task. Freeze both starting checkouts before either run. Keep the task prompt, settings, and available tools the same across arms. Develop the candidate using separate examples so it starts with the same evidence as the baseline.

From the StratumKB checkout, create the synthetic demo and prepare the baseline. Use a new controller directory for each comparison.

```sh
stratum demo ./demo
stratum snapshot freeze ./demo/snapshot \
  --knowledge ./demo/knowledge --source ./demo/source \
  --tool-wheel /absolute/path/to/stratumkb-0.1.0-py3-none-any.whl
stratum snapshot prepare ./demo/snapshot ./demo/baseline
stratum snapshot verify ./demo/baseline
```

Use `--knowledge-ref` and `--source-ref` to pin specific commits. For local inputs needed by a task, freeze each ignored original explicitly with `--include-knowledge` or `--include-source`. Generated text indexes are built separately in each arm.

For a knowledge-only project, omit `--source` when freezing. The snapshot and prepared trial contain only `workspace/knowledge/`; preparation builds and checks the index without an external source environment variable. `--include-source` requires a source checkout.

New snapshots use schema 2 and capture an explicitly selected wheel under `toolchain/`, separate from project data. The manifest records its package version and SHA-256. Full trial preparation creates a fresh external virtualenv under `~/.local/share/stratum/trial-venvs`, or under `--environment-root PATH`. Environments must be outside the snapshot, trial workspace, and current installation. The wheel installs offline with no dependencies. Environments are created at permanent paths; failed preparation removes its owned environment.

For a tooling candidate, build a separate wheel and use `prepare --tool-wheel CANDIDATE.whl`. The trial records the selected artifact independently of the frozen inputs. For knowledge-data changes, use `--patch PATH` and one `--allow-change PATH` per reviewed knowledge-relative file. Feature policy materialization remains separate from both code and knowledge patches.

Expose only the selected arm's workspace and its external runtime environment to the runner. Set `STRATUMKB_KNOWLEDGE_ROOT` and `STRATUMKB_SOURCE_ROOT` to the selected trial paths. Do not copy or move virtualenvs; for another machine, transfer the captured inputs/wheel and prepare a new environment there. Keep the controller, grading, logs, and other arm outside the agent's visible filesystem. The environment path in the trial manifest identifies local preparation, while `verify` checks captured wheel bytes and workspace inventories without requiring that disposable environment to remain installed.

Schema-1 snapshot verification and preparation retain their original captured-tools execution path for historical replay. New snapshots reject vendored runtime entry points. They do not modify historical manifests or captures.

## Compare source-only with full Stratum

To measure the combined contribution of Stratum tooling and accumulated knowledge,
prepare both arms from one frozen snapshot with a separate source checkout:

```sh
stratum snapshot prepare ./demo/snapshot ./demo/source-only --source-only
stratum snapshot prepare ./demo/snapshot ./demo/full-stratum
stratum snapshot verify ./demo/source-only
stratum snapshot verify ./demo/full-stratum
```

The source-only arm contains only `workspace/source/` (or
`workspace/stalker2-mods/` for legacy snapshots). Preparation preserves frozen
source bytes, file modes and instructions, omits the entire knowledge checkout,
and creates no Stratum runtime environment or index. It requires a frozen snapshot
with a separate source checkout and rejects patches, change allowlists, feature selections, replacement wheels, and environment-root overrides.
The trial manifest records `baseline_mode: source-only`, the snapshot ID,
`retained_source_inventory` and `omitted_knowledge_checkout`. Existing manifests
without a baseline mode retain their full-workspace interpretation.

This comparison changes available evidence as well as tooling; it does not
isolate tooling effects from knowledge effects. Hold the task, starting source,
model and settings, runtime, and outcome grading equivalent. Record setup
differences and use the same independently defined outcome tests.

The external runner must isolate each agent from the controller, other trials,
and external Stratum resources, including other checkouts, indexes and shared
agent memory. Mount only that arm's workspace and equivalent required task
runtime resources. Preparation establishes workspace contents; it does not
enforce filesystem isolation or launch agents.

Provide arm-specific setup instructions: in the full arm, point
`STRATUMKB_SOURCE_ROOT` at its source checkout and describe available Stratum
entry points; in the source-only arm, point the agent at its source checkout
and provide ordinary task/runtime setup without external Stratum access.
Preserve inherited source instructions unchanged, including any references to
unavailable Stratum resources. Inspect and record those references and explain
their unavailability in the arm's setup rather than silently rewriting files.
Record these setup prompts alongside the task and manifests. Verify both arms
before launch; subsequent task edits are expected to differ from the initial
trial inventories.
For capability ablations against identical evidence, use [feature policies](features.md)
and `prepare --features full|off|PATH`. Review the declared/effective switches and
policy identity separately from candidate implementation changes.

## Compare the logs

- Record the model, runner, settings, timestamps, tool log, patch or answer, and test results. Start with whether the arms achieved comparable outcomes.
- Compare reported input, cached input, and output tokens. Identify cumulative versus per-request fields. Report peak context only where recorded and label estimates. Keep missing telemetry distinct from zero.
- Compare time to first useful evidence and total elapsed time. Count retrieval, direct reads, editing, and validation separately. Record visible output bytes, truncation, repeated reads, and any compactions.
- Identify where the candidate changed an agent decision. Treat a single pair as evidence about that task and those settings. Review trial-generated knowledge for publication only after the comparison.

## Evaluation layers and current support

The workflow above is implemented in `src/stratumkb/context_snapshot.py`; demo initialization is in `src/stratumkb/context_demo.py`. `freeze` exports committed Git revisions and only explicitly declared ignored originals, not arbitrary dirty working-tree state. `prepare` normally rebuilds/checks generated indexes per arm, applies an optional reviewed patch restricted to allowlisted knowledge paths, and records inventories. `verify` detects inventory changes. Snapshot manifests establish starting byte identity, not semantic equivalence, agent isolation or successful engineering outcomes.

| Layer | Existing support | Required interpretation or additional work |
| --- | --- | --- |
| Regression | `tools/test_context_*.py`, `tests/test_consolidate_game_metadata.py`, CI | Synthetic correctness; not a representative relevance score or private corpus replay |
| Relevance judgments | Assertions for demo retrieval, scoped metadata routes, ambiguity and absent inputs | No standalone judged benchmark or metric runner; establish task-specific expected sources and ranking judgments before substantial changes |
| Source grounding | Pins, freshness checks, deep metadata resolution, snapshot hashes | Independently assess whether evidence supports the claim; static references do not establish behavior |
| Output/context budgets | Packet byte limits, bounded detail and pagination | Bytes are not model tokens; peak context and actual consumption need runner logs |
| End-to-end comparison | Pinned source/knowledge, separate arms, reviewed candidate paths | Run independent agents and grade implementation quality against the same acceptance tests |
| Runtime and model telemetry | None collected by StratumKB itself | External runner/export instrumentation required; do not fill missing values with zero |

Current regressions include source relocation and stale reads, docs-only workspaces without catalog or source, demo retry behavior, record/reference authoring, metadata variants and exact pagination, drift and publication failure, literal-code reference limitations, snapshot contamination resistance, and non-destructive consolidation. Test names and implementation are the detailed expectations; the tests are not a comprehensive domain relevance benchmark. No separately maintained held-out objective dataset or historical agent productivity measurement is distributed in this checkout.

## Representative evaluation design

Before substantial retrieval changes, define a small judged fixture set with original evidence locations and expected applicability. Include exact IDs, unfamiliar objective wording, alias variation, multiple plausible intents, no authored knowledge, unsupported formats, unavailable evidence, negative controls and real evidence gaps. An acceptable answer may be uncertainty plus a source-grounded next check. Do not reward an invented mechanism simply because it returns a result.

Keep development examples separate from held-out objectives and private grading materials. Freeze source and knowledge states before either arm runs, prohibit baseline findings from entering the candidate, and check that only reviewed implementation changes differ. Changing the corpus while changing tooling confounds the comparison; run a separate knowledge-expansion experiment if desired. Snapshot manifests and allowlists help audit equality but do not create filesystem isolation: the operator must enforce it.

Record retrieval relevance judgments (including rank and irrelevant duplicates), source accessibility, evidence correctness and unsupported claims independently of task completion. For engineering comparisons, use equivalent task prompts and runtime conditions, grade the produced patch/answer, run meaningful acceptance/regression tests, and inspect scope, maintainability and unintended changes. A passing retrieval fixture does not establish implementation quality; a passing implementation test does not establish practical usefulness across other tasks.

## Measurement definitions

These categories require explicit recording rather than inference from a successful search:

| Category | Measure | Available evidence |
| --- | --- | --- |
| Retrieval work | Calls by command, underlying reads/hashes/queries, build/check work | External tool logs for calls; underlying operation counts require instrumentation, not one-call assumptions |
| Other agent work | Direct reads, edits, validation, repeated/unsuccessful operations | Annotated runner logs; distinguish retries, no-result queries and redundant reads |
| Volume | Visible UTF-8 output bytes, truncation, context supplied | Captured outputs; packet budgets exist, total session context requires runner support |
| Model usage | Cached/uncached input, reasoning and output tokens, compactions, peak context | Provider/runner telemetry if exposed; identify cumulative versus incremental fields and unavailable categories |
| Latency | Time to first useful evidence and total execution time | Timestamped logs and independently defined useful-evidence event; include maintenance cost |
| Retrieval quality | Relevance/rank, ambiguity handling, omissions and negative controls | Independent expected-source judgments; no current aggregate scorer |
| Evidence quality | Locator resolution, pin validity, claim support, applicability | Original sources plus checks; historical association and target compatibility remain separate |
| Engineering outcome | Acceptance tests, regression outcomes, patch quality and remaining unknowns | Independent grading and runtime validation; not inferred from retrieval counts |

Count a tool invocation separately from its underlying operations (a single build can read many files). Report unsuccessful and repeated work rather than hiding it in totals. Do not estimate uncached input by subtracting unrelated counters. Label estimates and missing telemetry explicitly.

## Validation and historical results

[Documentation validation](../planning/validation.md) records the latest local synthetic checks and environment. Repository CI defines Python 3.12 regression commands; a local run on another interpreter is distinct evidence. Historical comments embedded in the legacy corpus consolidator describe prior captures and attribution, not independently reproduced measurements in this checkout. No retrieval score alone establishes reduced model usage, faster end-to-end engineering or improved productivity. Retain comparable source and knowledge snapshots so a later tooling version can be evaluated on equivalent starting evidence.

## Review the development workflow

For the next three development tasks with an available transcript, include known-source work as well as partial or previously investigated behavior when available. For each, record the task and transcript locator, what the agent already knew, the source or prior finding it discovered (or why direct inspection sufficed), whether it verified the original, and any concrete retrieval or setup friction. Check the timing against the relevant implementation decision. When evidence of saved work is missing, leave it unknown. Review the three observations together before proposing a CLI or integration change.
