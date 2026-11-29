# Using StratumKB with agents

Give your agent an engineering objective and let it manage the research workflow: discover relevant systems and implementation mechanisms, retrieve prior knowledge, inspect original sources, do the work, validate it and preserve useful discoveries. Once project instructions establish this behavior, you should not need to request searches, record authoring or index updates separately.

StratumKB supplies local, deterministic Python tools; your agent supplies the reasoning, decisions and execution. This workflow comes from persistent agent instructions, not a background service, automatic tool hook or agent orchestration framework. Use an agent that can run commands and read and write the project and its knowledge workspace.

The objective is to make knowledge cumulative without making mandatory agent context cumulative. Each investigation should reduce the cost of subsequent investigations.

## Set up once

The recommended arrangement keeps the engineering source and knowledge workspace separate:

```text
work/
├── project/             Source checkout the agent works on
└── project-knowledge/   StratumKB checkout with research and tools
```

You need Git, Python 3.12 or newer, and Python's SQLite with FTS5 support. Give the agent the actual source path, a StratumKB checkout it can copy or clone, and a new knowledge destination. The following setup task can be copied and filled in:

> Set up StratumKB for this project and make its use part of your normal engineering workflow.
>
> Project source: `/absolute/path/to/project`
> Existing StratumKB checkout: `/absolute/path/to/stratumkb`
> New knowledge workspace: `/absolute/path/to/project-knowledge`
>
> Read the project's existing instructions. Create the knowledge checkout from the supplied StratumKB checkout without modifying the original. Reuse the infrastructure, schemas and applicable domain configuration, but do not implicitly inherit another project's research, artifacts or generated indexes. Inspect the project and configure a focused set of existing source and documentation paths in `context/workspace.json`. Use `STRATUMKB_PROFILE=engineering` and `STRATUMKB_SOURCE_ROOT` pointing to the project for tool commands. Build and check the index, then verify that a relevant documentation or source query resolves to an original file.
>
> Identify useful existing engineering artifacts and any material research resource gaps. Do not perform speculative artifact generation or exhaustive collection during setup.
>
> Add the persistent workflow instructions below to the project's agent instruction file, preserving existing instructions and using these actual paths. This setup authorizes routine local research, relevant knowledge authoring and index maintenance in the knowledge workspace. Do not create speculative records just to populate it. Complete the setup and report the configured paths, validation and any real blocker.

The agent should choose input paths based on the project rather than assuming every repository has `src/` or `docs/`. A minimal configuration for a project with `src/` is:

```json
{"index_paths": ["source/src"]}
```

`source/` is a logical prefix resolving into the separate project checkout. Other paths, such as `docs/design.md`, resolve inside the knowledge workspace. The tools determine the knowledge root from their own location: the agent must run the tools **from the intended knowledge checkout**. It must set environment variables for its tool processes rather than assume they survive between sessions.

Text retrieval works without a taxonomy or authored records. The agent should create a minimal, project-appropriate taxonomy when a worthwhile structured record first needs one. No game installation or generated SDK is required for ordinary engineering projects.

Keep project-specific research and proprietary artifacts isolated unless their reuse is intentional. Import existing knowledge only when its source identity, applicability and compatibility can be established. Rebuild generated indexes for the new workspace rather than inheriting another project's indexed state. Colocated knowledge may be appropriate where supported, but the separate-checkout arrangement above is the workflow documented here.

## Persistent instructions for the agent

Place this block in the instruction file your agent actually reads, such as the project's `AGENTS.md`. Replace the paths and select the appropriate profile once. These instructions authorize relevant local knowledge maintenance as part of task completion; normal filesystem permissions and explicit task constraints still apply.

```text
Use StratumKB as part of the normal engineering workflow.

Source checkout: /absolute/path/to/project
Knowledge checkout: /absolute/path/to/project-knowledge
For StratumKB commands, set STRATUMKB_PROFILE=engineering and
STRATUMKB_SOURCE_ROOT to the source checkout. Run the tools located in the
knowledge checkout. Routine local research, relevant knowledge authoring and
index maintenance are authorized within the task's constraints.

Choose the least expensive useful research route. Use direct source access
for known locations, exact lookup for known identifiers, prior research for
familiar objectives, and bounded discovery for unfamiliar objectives. Use
subsystem and structured metadata discovery where supported. Fall back to
lexical search and original sources when retrieval is insufficient.

Check applicable index freshness before the first indexed reuse in a task.
Reuse successful checks while relevant inputs remain unchanged. Build missing
indexes or review and rebuild stale inputs as needed. Follow the separate
verification contracts for large structured artifacts where applicable.

Minimize context consumption and unnecessary operations. Reuse information
already in context, locate symbols before reading large files, batch related
inspections, and filter large datasets programmatically. Avoid repeated
searches, unchanged file reads, unnecessary checks and unrelated planning or
corpus inspection. Expand investigation only when evidence is insufficient.
Use focused tests during development and comprehensive checks at completion.

Discover candidate implementation mechanisms, inspect authoritative contracts,
resolve important uncertainty, and complete the requested work with
appropriate validation. Distinguish static inspection, reported observations,
hypotheses and executed experiments. Follow evidence to original sources.

Preserve non-obvious discoveries, reusable mechanisms, controlled results,
meaningful unsuccessful approaches and actionable open questions. Retrieve
related records first; update or link rather than duplicate them. Skip routine
source facts, generated inventories and unsupported speculation.

Use supported authoring and reference utilities. Stabilize cited sources
before pinning them. Preserve evidence scope, conditions, applicability and
uncertainty. Create a minimal project-appropriate taxonomy if needed.
Validate changed records and their links, then build/check affected indexes
once per coherent publication batch. Serialize builds. Never manually edit
generated indexes or hashes, or repin changed evidence without reviewing the
claim. Refresh stale affected indexes before relying on them again or handing
off completed research.

When an operation is unavailable, distinguish implementation, validation and
deployment blockers. Do not retry established restrictions without changed
conditions or a different authorized approach. Complete feasible work and
provide focused follow-up validation instructions. Never claim validation or
deployment that has not occurred.

Handle routine research and knowledge maintenance autonomously. Ask only when
missing information, authorization or an unresolved material decision blocks
safe progress. Respect explicit read-only constraints.

Report the engineering outcome, validation, relevant knowledge changes, index
status and material unresolved questions. Report failed knowledge updates or
freshness checks. Do not manufacture records when no reusable discovery was
made.
```

If your agent does not read `AGENTS.md`, install the same block in its supported project instructions. StratumKB does not install or enforce those instructions itself.

## Everyday use

After setup, your task prompt can stay focused on the engineering outcome:

> Fix [concrete problem]. Success means [observable behavior and relevant checks].

The persistent instructions supply the research and maintenance workflow. You should receive the implementation result and a concise account of relevant knowledge updates without having to follow up with “save this finding.”

The agent should discover how to accomplish the objective, not merely search for an existing answer. Prior research, subsystem organization, structured metadata, source code and documentation are complementary resources. A curated retrieval miss is not a reason to stop investigating.

### Choose a research route

There is no mandatory sequence of retrieval commands. Start with the least expensive operation that can advance the engineering task.

| Situation | Preferred route |
| --- | --- |
| Known file or function | Direct source access |
| Known technical identifier | Exact lookup or targeted `search` |
| Familiar engineering objective | `goal` or bounded `context` |
| Previously investigated problem | `history` and relevant evidence |
| Unfamiliar subsystem | Subsystem exploration, where supported by the domain profile |
| Unknown technical interface | Structured metadata discovery, where supported |
| Unknown implementation mechanism | Candidate interfaces, existing implementations, code references and available recipes |
| No curated result | Targeted documentation and source search |
| Uncertain behavior | Focused original-source investigation or controlled experiment |

Generic `goal` matches authored titles and aliases. It does not automatically infer every objective or search all source text. Multiple lexical search terms must all match, so narrow unsuccessful queries or use more appropriate technical terminology rather than repeatedly submitting the same broad question.

Specialized discovery operations depend on the configured domain profile. The generic engineering workflow does not require or imply access to Unreal-specific subsystem, reflection or object discovery. Consult [retrieval](retrieval.md) and the applicable domain documentation for supported operations.

### From discovery to implementation

The following is a conceptual workflow, not a requirement to run every stage or command for every task.

| Stage | Agent responsibility | Typical operation |
| --- | --- | --- |
| Orient | Identify the objective, relevant prior findings and unresolved research | `goal`, `history`, bounded `context` |
| Discover | Find relevant subsystems, interfaces, resources and candidate mechanisms | Domain-supported discovery, `search --kind doc`, `search --kind source` |
| Inspect | Verify original evidence, implementation examples and applicable contracts | `show`, `read`, direct source tools |
| Investigate | Resolve uncertainty that materially affects implementation | Targeted inspection, diagnostics, controlled experiments |
| Work | Implement and validate the requested behavior | Project editor, build and tests |
| Preserve | Update relevant knowledge with supported evidence and limitations | `context_author.py template`, `ref`, `check` |
| Refresh | Publish a coherent batch and verify freshness | `context_index.py build`, then `check` |

When sufficient information is already available, proceed directly to implementation. When discovery only identifies a possible mechanism, inspect authoritative sources and establish whether it can achieve the intended behavior. The existence of an interface does not prove that the system uses it in a particular way.

### Context and execution efficiency

A `context` packet is an orientation aid with a UTF-8 byte budget, not a model-token budget. Inspect omission notices and follow stable IDs or original locators only when additional evidence is needed.

Prefer progressive disclosure: a compact orientation, focused candidates, relevant details, then original evidence. Do not load entire inventories, large generated artifacts or project histories to answer a narrow question. Use deterministic filtering and aggregation for bulk operations. Reuse results already available in context and avoid reading overlapping sections without a reason.

Optimize total engineering cost rather than individual tool counts or response sizes. A small response that forces many redundant follow-ups may be less useful than one well-scoped result; a batched command returning an enormous inventory may consume more context than several targeted reads.

### Index freshness

Freshness checks establish whether indexed results can be relied upon; they are not mandatory before direct source inspection or every repeated query.

| Situation | Expected action |
| --- | --- |
| First indexed retrieval in a task | Check the applicable index |
| Repeated retrieval against unchanged inputs | Reuse the established freshness check |
| Missing or stale index | Review relevant configuration and inputs, build and check before indexed reuse |
| Relevant indexed inputs change | Treat the prior freshness assumption as invalid |
| Knowledge records are being authored | Validate the changed records locally |
| Coherent publication batch is complete | Build and check affected indexes |
| Large structured metadata is needed | Use the domain-specific metadata freshness and source-resolution contracts |

Ordinary text and authored-knowledge maintenance should not require regeneration of a separate large metadata corpus unless its inputs or applicable contracts require it. Original-byte verification, historical artifact provenance, target-version applicability and runtime behavior are distinct checks.

## Engineering artifacts

Some engineering environments expose valuable information through generated resources rather than ordinary source and documentation. Examples include symbol tables, compiler metadata, API descriptions, dependency information, reflection dumps, generated SDKs and runtime observations.

During workspace setup or focused research, identify which existing artifacts are useful and whether missing resources materially limit discovery. Where the applicable tooling and domain workflows support it, generate or collect those resources and ingest them through the appropriate extraction mechanisms. Preserve original outputs, tool versions, source and build identity, generation conditions and meaningful variants.

Artifact generation may be automated, manual or runtime-dependent. Respect execution permissions and the availability of the necessary environment. Do not regenerate large datasets or perform live interventions merely to populate a knowledge workspace.

Generated metadata and authored knowledge serve different purposes. Metadata represents mechanically extractable information; authored records preserve interpreted findings and their supporting evidence. Do not create individual research records for every extracted symbol or object.

The generalized artifact generation framework remains an evolving capability. Consult [artifact documentation](artifacts.md) and [domain adapters](domain-adapters.md) for current support and planned extensions. Unreal Engine and UE4SS provide the initial artifact-rich example; their requirements are not universal prerequisites for engineering projects.

## Try the workflow on the demo

Before connecting a real project, give the agent this self-contained task from a StratumKB checkout:

> Create a fresh synthetic demo with `tools/context_demo.py` at a new writable destination. Use its `knowledge` and `source` checkouts with the engineering profile. Investigate how retries are delayed, how many attempts are allowed by default, and what happens after the last failure. Inspect the policy and original implementation, and distinguish inspection from any behavior you execute.
>
> Leave the demo source code unchanged. You may write relevant research in its knowledge checkout. Preserve a scoped, reusable discovery using the supported record schema and generated source references; validate the record, rebuild/check the index, and demonstrate that a later query retrieves it. Test both direct record retrieval and high-level discovery through the supported record types and relationships. If a particular retrieval route does not support the record type, explain the limitation rather than claiming success. Report the answer, evidence, validation and record IDs. Complete this workflow without waiting for reminders between steps.

The agent creates the workspace with `python3 tools/context_demo.py DEST`, where `DEST` must not exist. The initial demo contains policy documentation, queue source and a taxonomy, but no authored research. A “No curated match” response is expected at first. The agent should fall back to source/document search, inspect the originals, and preserve a useful connected finding before the final retrieval check.

Useful command forms for that walkthrough are shown below as a reference for the agent. Run them from the generated knowledge checkout, with the engineering profile and source root set to the corresponding demo source checkout. The agent chooses the query and record fields based on the evidence:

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

Direct retrieval by evidence ID proves that the record is accessible, not that an unfamiliar objective can discover it. If high-level discovery requires a linked capability or another supported record type, author that relationship only when justified by the evidence and validate it using the documented schema. Do not invent a capability to make the demonstration pass.

### Beyond the introductory demo

The retry-policy walkthrough demonstrates the knowledge lifecycle. For a deeper evaluation, use an independent copy of the demo or a real engineering project and ask the agent to implement and validate a meaningful change, such as a configurable retry strategy. Evaluate whether previous findings help the agent reach the relevant implementation without repeating research.

An artifact-driven exercise is a further evaluation direction: generate or ingest structured resources using supported domain workflows, discover unfamiliar interfaces and investigate a candidate mechanism. These are suggested follow-up exercises, not claims that additional packaged demos or generalized artifact generators already exist.
s
## Automatic maintenance and honest limits

Relevant knowledge should grow through useful investigations, not through a requirement to create a record on every turn. Preserve non-obvious mechanisms, experiment conditions, meaningful negative results and specific next checks. Keep authored records, documentation and relevant evidence in version control under the project's Git conventions; generated indexes can be rebuilt.

When a source changes, review whether existing claims still hold before updating pins. Historical evidence may need to remain historical. When records overlap, prefer updating or linking existing research, with explicit supersession when appropriate. Stabilize sources, validate selected records and their links, and publish once per coherent batch instead of rebuilding after every edit.

| Situation | Expected autonomous response |
| --- | --- |
| Missing or stale index | Inspect configuration or changed inputs; build and check before indexed reuse |
| No curated match | Search selected documentation/source, use supported structured discovery or access originals directly |
| No text match | Try fewer terms, alternative terminology and inspect coverage; adjust selected paths when justified |
| Missing artifact or source | Complete independent work; identify the missing evidence and the smallest useful collection step |
| Established permission or filesystem restriction | Do not retry without changed conditions or a different authorized approach |
| Unavailable live runtime or equipment | Complete feasible offline work and provide focused follow-up validation instructions |
| Changed citation | Review the claim before repinning; preserve meaningful historical evidence |
| No worthwhile new knowledge | Finish without creating filler records |
| Record validation failure | Correct schema or evidence problems; do not weaken validation to publish |

### Completion and reporting

Distinguish implementation blockers from validation and deployment blockers. An implementation may be ready for user testing without being runtime-validated or deployed. Complete all feasible engineering, offline validation, documentation and relevant knowledge maintenance within the task's scope. Do not let unavailable optional operations prevent otherwise deliverable work.

The final report should identify the engineering result, checks performed, remaining validation or deployment limitations, relevant knowledge changes and index status. Report failed knowledge updates and freshness checks explicitly even when the engineering task succeeds. If no reusable discovery warranted a record, say so briefly rather than manufacturing one.

Automatic maintenance does not make evidence complete, establish runtime behavior or guarantee that an agent will follow its instructions. Evaluate the workflow through actual engineering tasks. Use [the evaluation guide](evaluation.md) for controlled comparisons, including tool usage, context consumption, discovery quality and implementation correctness.

For field rules and record examples, consult [knowledge authoring](knowledge.md#authoring-workflow). For command behavior, consult [retrieval](retrieval.md). For domain-specific setup, consult [the STALKER 2 setup](../examples/stalker2.md) for the optional Unreal/UE4SS profile.
