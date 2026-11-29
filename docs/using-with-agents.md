# Using StratumKB with agents

Give your agent an engineering objective and let it manage the research workflow: retrieve prior knowledge, inspect original sources, do the work, validate it and preserve relevant discoveries. Once project instructions establish this behavior, you should not need to request searches, record authoring or index updates separately.

StratumKB supplies local Python tools; your agent supplies the decisions and executes the workflow. This behavior comes from persistent agent instructions, not a background service or automatic tool hook. Use an agent that can run commands and read and write the project and its knowledge workspace.

## Set up once

Keep the source project and knowledge workspace separate:

```text
work/
├── project/             Source checkout the agent works on
└── project-knowledge/   StratumKB checkout with research and tools
```

You need Git, Python 3.12 or newer, and Python's SQLite with FTS5 support. Give the agent the actual source path, a StratumKB checkout it can copy/clone, and a new knowledge destination. The following is a setup task you can copy and fill in:

> Set up StratumKB for this project and make its use part of your normal engineering workflow.
>
> Project source: `/absolute/path/to/project`
> Existing StratumKB checkout: `/absolute/path/to/stratumkb`
> New knowledge workspace: `/absolute/path/to/project-knowledge`
>
> Read the project's existing instructions. Create the knowledge checkout from the supplied StratumKB checkout without modifying the original. Inspect the project and configure a focused set of existing source/documentation paths in `context/workspace.json`. Use `STRATUMKB_PROFILE=engineering` and `STRATUMKB_SOURCE_ROOT` pointing to the project for tool commands. Build and check the index, then verify that a relevant documentation or source query resolves to an original file.
>
> Add the persistent workflow instructions below to the project's agent instruction file, preserving existing instructions and using these actual paths. This setup authorizes routine local research, relevant knowledge authoring and index maintenance in the knowledge workspace. Do not create speculative records just to populate it. Complete the setup and report the configured paths, validation and any real blocker.

The agent should choose input paths based on the project rather than assuming every repository has `src/` or `docs/`. A minimal configuration for a project with `src/` is:

```json
{"index_paths": ["source/src"]}
```

`source/` is a logical prefix resolving into the separate project checkout. Other paths, such as `docs/design.md`, resolve inside the knowledge workspace. The tools determine the knowledge root from their own location: the agent must run the tools **from the intended knowledge checkout**. It must set environment variables for its tool processes rather than assume they survive between sessions.

Text retrieval works without a taxonomy or authored records. The agent should create a project-appropriate taxonomy when a worthwhile structured record first needs one. No game installation or generated SDK is required for ordinary engineering projects.

## Persistent instructions for the agent

Place this block in the instruction file your agent actually reads, such as the project's `AGENTS.md`. Replace the two paths once. These instructions authorize relevant local knowledge maintenance as part of task completion; normal filesystem permissions and explicit task constraints still apply.

```text
Use StratumKB as part of your engineering workflow.

Source checkout: /absolute/path/to/project
Knowledge checkout: /absolute/path/to/project-knowledge
For StratumKB commands, set STRATUMKB_PROFILE=engineering and
STRATUMKB_SOURCE_ROOT to the source checkout. Run the tools located in the
knowledge checkout. You may maintain relevant research and generated indexes
there as part of the task without asking for a separate reminder or approval.

Before unfamiliar work, retrieve relevant prior knowledge with goal/history
or a bounded context packet. Check index freshness before relying on indexed
results; build a missing index or review and rebuild stale inputs as needed.
Fall back to targeted lexical search and original sources when no record
matches. Use direct source access when the location is already known. Do not
load the entire corpus or StratumKB implementation plans for ordinary tasks.

Follow evidence to originals before relying on a claim. Distinguish static
inspection, reported observations, hypotheses and executed validation.
Complete the requested implementation and appropriate project checks.

During and after useful investigation, preserve discoveries that will reduce
future work: non-obvious mechanisms, controlled results, meaningful failed
approaches, limitations and actionable open questions. Retrieve related records
first; update or link them rather than duplicate them. Skip routine facts,
mechanically extractable inventories and unsupported speculation.

Use supported templates and the reference utility to construct records and
source pins. Stabilize cited files before pinning them. Keep evidence scope,
conditions, applicability and uncertainty explicit. Never promote static
references into runtime claims or repin changed evidence without reviewing it.
If needed, create a minimal project-appropriate taxonomy using the documented
schema. Validate selected records and their links, then build/check once for
the coherent batch. Serialize builds; never edit generated indexes or hashes.
Refresh stale affected indexes after source changes before relying on them
again or handing off the completed research.

Handle ordinary searches, authoring, validation and maintenance autonomously.
Ask only when missing information, a required permission or an unresolved
choice materially blocks safe progress. Respect explicit read-only constraints;
if knowledge cannot be written, finish feasible work and report the gap.

In the final report, include the engineering outcome, validation, knowledge
records added or updated, index status and material unresolved questions.
If no discovery warranted a record, say so briefly; do not manufacture one.
```

If your agent does not read `AGENTS.md`, install the same block in its supported project instructions. StratumKB does not install or enforce those instructions itself.

## Everyday use

After setup, your task prompt can stay focused on the engineering outcome:

> Fix [concrete problem]. Success means [observable behavior and relevant checks].

The persistent instructions supply the retrieval and maintenance workflow. You should receive the implementation result and a concise account of relevant knowledge updates without having to follow up with “save this finding.” The agent should continue ordinary work when retrieval returns nothing and use the sources it discovers to improve future research where useful.

| Stage | Agent responsibility | Typical tool |
| --- | --- | --- |
| Orient | Retrieve relevant prior findings and unresolved research | `goal`, `history`, bounded `context` |
| Discover | Find useful documents and implementation when research is missing | `search --kind doc`, `search --kind source` |
| Inspect | Verify the original evidence and relevant code | `show`, `read`, direct source tools |
| Work | Implement and validate the requested behavior | Project editor, build and tests |
| Preserve | Update relevant knowledge with supported evidence and limitations | `context_author.py template`, `ref`, `check` |
| Refresh | Publish a coherent batch and verify freshness | `context_index.py build`, then `check` |

The agent chooses which operations are useful; this is not a requirement to run every command for every task. Generic `goal` matches authored titles and aliases. It does not automatically infer every objective or search all source text. Multiple lexical search terms must all match, so the agent should narrow unsuccessful queries rather than repeatedly submit the same broad question.

A `context` packet is an orientation aid with a UTF-8 byte budget, not a model-token budget. The agent should inspect omission notices and follow IDs or original locators when more evidence is needed.

## Try the workflow on the demo

Before connecting a real project, give the agent this self-contained task from a StratumKB checkout:

> Create a fresh synthetic demo with `tools/context_demo.py` at a new writable destination. Use its `knowledge` and `source` checkouts with the engineering profile. Investigate how retries are delayed, how many attempts are allowed by default, and what happens after the last failure. Inspect the policy and original implementation, and distinguish inspection from any behavior you execute.
>
> Leave the demo source code unchanged. You may write relevant research in its knowledge checkout. Preserve a scoped, reusable discovery using the supported record schema and generated source references; validate the record, rebuild/check the index, and demonstrate that a later query retrieves it. Report the answer, evidence, validation and record IDs. Complete this workflow without waiting for reminders between steps.

The agent creates the workspace with `python3 tools/context_demo.py DEST`, where `DEST` must not exist. The initial demo contains policy documentation, queue source and a taxonomy, but no authored research. A “No curated match” response is expected at first. The agent should fall back to source/document search, inspect the originals, and preserve a useful connected finding before the final retrieval check.

Useful command forms for that walkthrough are shown below as a reference for the agent. It chooses the query and record fields based on the evidence:

```sh
python3 tools/context_index.py search backoff --kind doc
python3 tools/context_index.py search retry_delay --kind source
python3 tools/context_index.py read source/src/queue.py --line 1 --lines 60
python3 tools/context_author.py template evidence evidence:retry-policy
python3 tools/context_author.py ref source/src/retry.py 'def retry_delay'
```

`template` and `ref` print JSON; the agent must fill and save the record. Templates contain empty fields and are not valid records until completed. Once it has saved `context/knowledge/retry-policy.json`, it can validate and publish:

```sh
python3 tools/context_author.py check context/knowledge/retry-policy.json
python3 tools/context_index.py build
python3 tools/context_index.py check
python3 tools/context_index.py show evidence:retry-policy
python3 tools/context_index.py context 'retry policy' --budget 1800
```

A useful answer identifies the capped exponential delay, the default three attempts and the final exception. A useful record scopes its claims to the actual evidence; reading code alone does not justify a runtime validation claim.

## Automatic maintenance and honest limits

Relevant knowledge should grow through completed investigations, not through a requirement to create a record on every turn. Preserve non-obvious mechanisms, experiment conditions, meaningful negative results and specific next checks. Keep authored records, documentation and relevant evidence in version control under the project's Git conventions; generated indexes can be rebuilt.

When a source changes, the agent should review whether existing claims still hold before updating pins. Historical evidence may need to remain historical. When records overlap, prefer updating or linking existing research, with explicit supersession when appropriate. Stabilize sources, validate selected records, and publish once per coherent batch instead of rebuilding after every edit.

| Situation | Expected autonomous response |
| --- | --- |
| Missing or stale index | Inspect configuration/changed inputs, build and check before indexed reuse |
| No curated match | Search selected documentation/source or use direct source access |
| No text match | Try fewer terms and inspect coverage; adjust selected paths when justified by the task |
| Missing source or permission | Complete independent work and report the specific missing resource or required permission |
| Changed citation | Review the claim before repinning; preserve meaningful historical evidence |
| No worthwhile new knowledge | Finish the task without creating filler records |
| Record validation failure | Correct schema/evidence problems; do not weaken validation to publish |

The agent should report a failed knowledge update or freshness check explicitly, even when the engineering task succeeds. Automatic maintenance does not make evidence complete or establish runtime behavior. For field rules and examples, consult [knowledge authoring](knowledge.md#authoring-workflow); for command behavior, consult [retrieval](retrieval.md). Use the [STALKER 2 setup](../examples/stalker2.md) for the optional Unreal/UE4SS profile, and the [evaluation guide](evaluation.md) for comparing agent runs.
