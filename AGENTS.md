# StratumKB — Agent Instructions

## Start here

Select the appropriate workflow for the current task.

- **Tool development:** Read the current implementation handoff, relevant architectural contracts, implementation files and tests.
- **Resume a milestone:** Read the handoff, active milestone requirements and acceptance criteria. Resume from the smallest outstanding task.
- **Engineering tasks using StratumKB:** Begin with applicable project instructions and existing source. Use bounded knowledge retrieval for unfamiliar objectives. Do not load tool implementation plans or corpus maintenance documentation unnecessarily.
- **Focused research:** Start with known sources, exact identifiers or targeted discovery. Retrieve previous findings before repeating investigations.
- **Artifact and corpus maintenance:** Read the relevant artifact documentation, manifests and maintenance procedures. Verify local resource availability before depending on generated artifacts.

Read only the documentation necessary for the current task. Planned functionality must not be treated as implemented until validated.

## Execution efficiency

### StratumKB's own knowledge base

This checkout is also the knowledge workspace for StratumKB itself. Use its
`tools/context_index.py` and `tools/context_author.py` with
`STRATUMKB_PROFILE=engineering`. Sources are colocated: use repository-relative
paths and do not set `STRATUMKB_SOURCE_ROOT` to this checkout.

Check index freshness before the first indexed reuse in a task; review and
build missing or stale inputs before relying on results. Use direct source
access for known locations and bounded retrieval for unfamiliar objectives.
The configured scope and example commands are in `docs/self-knowledge.md`.

Document production tool functions, methods and classes in source docstrings.
Run `python3 tools/context_tooldocs.py` before the first KB build in a fresh
checkout and after production tool changes, then rebuild/check the index.
Before reusing the generated reference, run
`python3 tools/context_tooldocs.py --check`; reuse a successful result while
tool inputs remain unchanged. Index freshness does not establish that the
reference matches current source. The generated Markdown remains untracked.

Routine relevant research, authored knowledge maintenance and local index
builds are authorized. Preserve useful discoveries under `context/knowledge/`
using the supported schema and reference utility; add a minimal taxonomy when
the first worthwhile record needs one. Validate changed records, then build
and check once per coherent batch. Do not manufacture records to fill the KB.

Treat context consumption, reasoning effort, tool calls and elapsed time as constrained resources.

- Reuse information already available in context.
- Locate relevant symbols and sections before reading large files.
- Prefer targeted searches and bounded source reads.
- Batch related inspections and independent operations where practical.
- Filter and aggregate large datasets programmatically.
- Avoid repeating unchanged searches, inspections and successful checks.
- Use deterministic scripts for bulk extraction, classification, transformation and validation.
- Reserve model reasoning for interpretation, ambiguity, architectural judgment and discovery.
- Use focused tests during development and comprehensive validation at completion boundaries.
- Avoid speculative research, redundant architectural reviews and unnecessarily large intermediate reports.

Escalate investigation depth when evidence is insufficient.

Optimize total task cost rather than minimizing individual operations at the expense of correctness.

## Implementation principles

Extend existing infrastructure rather than introducing parallel systems.

- Prefer the simplest implementation satisfying current requirements.
- Reuse existing schemas, utilities, validation logic and conventions.
- Keep infrastructure local, deterministic, inspectable and CLI-first.
- Maintain independence from particular models, providers and agent frameworks.
- Separate domain-independent infrastructure from domain-specific behavior.
- Preserve existing functionality and established architectural contracts.
- Introduce abstractions and dependencies only when justified by demonstrated requirements.
- Deliver useful end-to-end capabilities before expanding coverage.

Do not revisit established decisions without contradictory evidence or changed requirements.

Do not expand into unrelated milestones, paused work or engineering project modifications.

## Source and evidence integrity

Original sources remain authoritative.

Keep the following independent:

- Source identity and freshness.
- Historical artifact provenance.
- Target-version compatibility.
- Evidence validity.
- Observed runtime behavior.

Distinguish generated metadata from authored knowledge, definitions from instances, and captured values from live state.

Static references do not establish execution, dependencies, causality or behavioral correctness.

Preserve meaningful artifact variants and capture-specific observations. Do not silently conflate incompatible definitions or promote historical observations into current capabilities.

Generated indexes and projections must remain reproducible from authoritative inputs.

Do not manually edit generated databases, source hashes or derived indexes.

## Retrieval development

Preserve exact lookup as a first-class operation.

Support discovery from high-level objectives without requiring agents to know exact technical terminology or possess existing authored knowledge.

Keep domain classification independent from implementation mechanisms.

Prefer compact, ranked and source-linked results with progressive disclosure.

Avoid duplicate information, loosely related matches and unnecessary source excerpts. Preserve uncertainty, applicability, omissions and meaningful source locators.

Context packets provide orientation and retrieval direction; they do not replace authoritative implementation contracts.

Do not introduce mandatory model inference into indexing or retrieval.

## Validation

Run checks appropriate to the change and the documented acceptance criteria.

Preserve existing regression coverage. Establish representative evaluation requirements before making substantial retrieval changes.

Use original evidence and independently established expectations to validate behavior.

Include unfamiliar objectives, ambiguity, negative controls and genuine evidence gaps.

Distinguish:

- Static verification from runtime validation.
- Retrieval improvements from agent productivity improvements.
- Passing implementation tests from demonstrated practical usefulness.

Keep test outputs and temporary artifacts separate from canonical sources.

Do not run concurrent builds against the same generated index unless explicitly supported.

## Environmental limitations

When an artifact, runtime, permission, diagnostic tool or writable destination is unavailable, determine whether it blocks implementation, validation or deployment.

Do not retry an established restriction unless conditions change or a different authorized approach exists.

Complete feasible work and provide a focused procedure for outstanding user-dependent validation.

Do not allow optional investigations to block otherwise deliverable work.

Never claim validation or deployment that has not occurred.

## Knowledge maintenance

Preserve reusable discoveries that will reduce future research costs.

Record meaningful:

- Implementation mechanisms.
- Observations and hypotheses.
- Controlled experiments and findings.
- Unsuccessful approaches.
- Open research questions.
- Retrieval deficiencies.

Record evidence, conditions, applicability, limitations and restoration requirements where relevant.

Avoid recording routine source facts, mechanically extractable metadata, duplicate findings or speculative conclusions without research value.

Prefer updating or linking existing records when appropriate.

Stabilize relevant source files, construct and verify references, validate changed records, then rebuild and check affected indexes.

Do not fabricate findings or weaken validation requirements to publish a record.

## Milestone execution

Implement and validate one coherent milestone at a time.

At completion or a genuine blocker, update the persistent handoff with:

- Completed work and implementation locations.
- Current execution state.
- Material architectural decisions.
- Validation results.
- Remaining limitations and blockers.
- The next concrete implementation task.

Keep the handoff sufficiently compact for a fresh agent to resume without reconstructing project history.

Link detailed evidence instead of duplicating it.

Stop at the milestone boundary unless subsequent work is explicitly authorized.

## Documentation and Git

Maintain clear responsibilities:

- `AGENTS.md`: Operational instructions.
- `GOAL.md`: Enduring objectives and architectural principles.
- `README.md`: Project overview and supported entry points.
- `TODO.md` or roadmap: High-level development direction.
- Planning documents: Architecture, milestones, acceptance criteria and execution state.
- Usage documentation: Implemented interfaces and supported workflows.

Keep documentation synchronized with actual functionality.

Preserve unrelated working-tree changes. Follow repository Git conventions and commit meaningful, independently reviewable changes with descriptive messages and relevant context for future agents.

Report implementation outcomes, validation results, significant decisions and remaining limitations.

**Every investigation should make the next investigation cheaper.**
