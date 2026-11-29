# Using StratumKB with agents

StratumKB gives your coding agent a searchable set of project sources and a place to keep useful research between sessions. You give the agent an engineering task; it runs local commands to find previous findings, inspect evidence, make changes and validate them.

You can use any agent that can run Python commands and read local files. There is no model account to connect or agent integration to install. StratumKB does not run the agent or automatically add information to its context. The agent uses its CLI, or you run commands and share the relevant output.

## Try one task first

You need Git, Python 3.12 or newer, and Python's SQLite with FTS5 support. Start in the StratumKB checkout and choose a destination that does not already exist:

```sh
python3 tools/context_demo.py ./agent-demo
cd agent-demo/knowledge
export STRATUMKB_PROFILE=engineering
export STRATUMKB_SOURCE_ROOT="$(cd ../source && pwd -P)"
python3 tools/context_index.py check
```

This creates two small Git repositories: `knowledge/` contains the tools and retry-policy documentation; `source/` contains a Python job queue. The demo builds its index automatically.

Open your agent with access to both directories. Start it from this shell if it inherits environment variables; otherwise give it the absolute paths and have it set those variables for its commands. Give it this task:

> Investigate the synthetic job queue in this demo. Explain how retries are delayed, how many attempts are allowed by default, and what happens after the last failure. Use StratumKB to find relevant documentation and source, then inspect the originals. Distinguish what the code says from anything you actually execute. Cite paths and line numbers. Do not change the code.
>
> The knowledge workspace is the current directory. The source checkout is the sibling `../source` directory. Use the engineering profile. Start with `docs/retry-policy.md` if discovery returns no curated knowledge.

The agent can begin with:

```sh
python3 tools/context_index.py goal 'retry policy'
python3 tools/context_index.py search backoff --kind doc
python3 tools/context_index.py search retry_delay --kind source
python3 tools/context_index.py read source/src/retry.py --line 1 --lines 40
python3 tools/context_index.py read source/src/queue.py --line 1 --lines 60
```

The initial demo has no authored research records. A “No curated match” response from `goal` is expected; lexical `search` still finds documentation and code. A useful answer should identify the capped exponential delay, the default three attempts and the final exception, with evidence from the policy and queue implementation. It should state whether behavior was tested or only inspected.

## Connect your own project

Keep the knowledge workspace separate from the project you are changing. This makes the project sources easy to relocate and keeps research separate from product code.

```text
work/
├── project/             Your existing source checkout
└── project-knowledge/   A StratumKB checkout for this project's research
```

Clone StratumKB into `project-knowledge/` using your usual Git workflow. In that checkout, create `context/workspace.json`:

```json
{"index_paths": ["source/src"]}
```

This example assumes your project has a `src/` directory. Change the list to existing paths you want searchable: for example `source/lib`, `source/docs`, or individual files such as `source/README.md`. You can also select a local `docs` directory in the knowledge workspace. Start with the relevant parts of the project rather than indexing everything.

From `project-knowledge/`, set the source location and build:

```sh
export STRATUMKB_PROFILE=engineering
export STRATUMKB_SOURCE_ROOT=/absolute/path/to/work/project
python3 tools/context_index.py build
python3 tools/context_index.py check
```

Replace the absolute path before running. A citation such as `source/src/retry.py` now refers to a file in the project checkout; a citation such as `docs/design.md` refers to the knowledge workspace. The `source/` prefix is a logical name, so you do not copy project files into a directory named `source` inside the knowledge workspace.

The tools determine the knowledge root from their own location. Run the tools in **your knowledge checkout**, not another StratumKB checkout, even if your shell is currently inside the project.

You can start with text search alone. No taxonomy, authored records, game installation or generated SDK is required. Add structured knowledge when you have a discovery worth preserving.

## Give the agent a task and working rules

State the desired outcome and how to verify it. Include both checkout paths, the relevant environment variables and any limits on changes. For example:

> In `/absolute/path/to/project`, fix [concrete problem]. Success means [observable behavior and relevant checks]. The StratumKB knowledge checkout is `/absolute/path/to/project-knowledge`. Use `STRATUMKB_PROFILE=engineering` and set `STRATUMKB_SOURCE_ROOT` to the project path for retrieval commands.
>
> Read the project's own instructions first. Check the knowledge index, retrieve relevant prior research, and fall back to targeted documentation/source search when no record matches. Inspect original evidence before relying on a claim. Implement the change and run appropriate validation. Preserve any reusable discovery with its evidence and limitations. Report the changed files, checks performed and remaining uncertainty.

For repeated use, add a short instruction like this to your agent's project instructions, using the actual knowledge path. Keep the project's existing instructions and precedence rules intact:

> For unfamiliar engineering tasks, use the StratumKB tools in [knowledge path] to retrieve relevant research and discover sources. Follow citations to originals. Use direct source access when the location is already known. Preserve reusable findings after validation. Do not load StratumKB's implementation plans unless changing StratumKB itself.

You do not need to paste the whole knowledge corpus or architecture documentation into each conversation.

## What a normal session looks like

| Stage | What you ask the agent to do | Typical tool |
| --- | --- | --- |
| Orient | Find previous research for the task | `goal 'task phrase'`, `history 'task phrase'` |
| Discover | Find useful docs and symbols when research is missing | `search TERM --kind doc` or `--kind source` |
| Inspect | Read evidence and relevant implementation | `show RECORD_ID`, `read PATH --line N` and direct source tools |
| Work | Implement and test the requested behavior | The project's normal editor, build and test commands |
| Preserve | Record a reusable result and its conditions | `context_author.py template`, `ref`, `check` |
| Publish | Refresh the searchable knowledge after a coherent batch | `context_index.py build`, then `check` |

Use concrete terms for text search: multiple terms must all match. If a broad question returns nothing, try a shorter phrase, a symbol or terminology from the project's docs. Generic `goal` matches authored titles and aliases; it does not understand every possible objective or automatically search all source text.

When records exist, `context` creates a compact orientation packet:

```sh
python3 tools/context_index.py context 'retry policy' --budget 1800
```

The budget is UTF-8 bytes, not model tokens. Read omission notices and follow record IDs or source locators for more detail. A packet can be useful at session startup, but it does not replace the implementation contract or complete source inspection.

## Keep the discoveries that will help next time

After useful work, ask:

> Preserve the reusable discovery from this task in the knowledge checkout. First check for related records. Use the supported templates and source-reference utility. Record what was observed, what was tested, the conditions and any limitations. Keep untested interpretations hypothetical. Validate the selected records before rebuilding and checking the full index.

Good candidates include a non-obvious implementation mechanism, a controlled experiment, an unsuccessful approach with an explanation, or a specific unresolved question. A list of facts readily extracted from source usually needs no authored record.

Before the first record, create `context/knowledge/taxonomy.json` using the [demo taxonomy](../fixtures/demo/knowledge/context/knowledge/taxonomy.json) as a shape reference, with your own domain and mechanism labels. For record fields and valid examples, use [knowledge authoring](knowledge.md#authoring-workflow). An agent can obtain a draft and a source citation with:

```sh
python3 tools/context_author.py template evidence evidence:retry-policy
python3 tools/context_author.py ref source/src/retry.py 'def retry_delay'
```

These commands print JSON; they do not save a record. Templates contain empty fields that must be filled. In your project, use its actual path and a unique literal anchor. The reference utility computes the source hash; have the agent use that output rather than inventing a citation.

Once records are written, check them before publication:

```sh
python3 tools/context_author.py check context/knowledge/retry-policy.json
python3 tools/context_index.py build
python3 tools/context_index.py check
```

The example filename assumes the agent saved that record. Keep authored records, documentation and relevant evidence in version control. Generated indexes can be rebuilt. Finish by asking the agent for the record IDs and the next concrete investigation, so a later session has an efficient starting point.

## Handle changes and missing results

| Situation | Next step |
| --- | --- |
| `check` reports stale inputs | Review what changed, rebuild and check again. After source edits, old indexed excerpts may no longer be usable. |
| No curated answer | Use lexical search and original sources. Missing authored research does not mean the project lacks the capability. |
| No text matches | Try fewer terms, confirm the file is selected in `index_paths`, or use direct source search. |
| A source path fails | Check the source environment variable, checkout availability and logical path. External roots must be separate from the knowledge checkout. |
| A citation's hash changed | Review whether the old claim still holds before creating a new pin. Preserve meaningful historical results. |
| Context omits entries | Inspect a returned ID with `show`, narrow the query, or increase the packet budget. |

Run builds one at a time. Reading a static declaration or passing a freshness check does not prove runtime behavior. Ask the agent to run the project's appropriate tests when the task requires that proof.

For the existing Unreal/UE4SS workflow, use the [STALKER 2 setup](../examples/stalker2.md). To compare agent runs fairly, use the [evaluation guide](evaluation.md). For command options beyond this walkthrough, use the [retrieval reference](retrieval.md).
