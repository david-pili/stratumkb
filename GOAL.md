# StratumKB — Project Goal

## Objective

Develop a local, domain-aware knowledge and discovery system that significantly reduces the time, context consumption and repeated investigation required for AI-assisted engineering.

Enable agents to progress from unfamiliar engineering objectives to informed, source-grounded and testable implementations.

An agent should be able to discover:

- Relevant systems and subsystems.
- Available and candidate implementation mechanisms.
- Technical interfaces, symbols, configuration and resources.
- Existing implementations and reusable engineering patterns.
- Previous research, including unsuccessful approaches.
- Established capabilities and their validation status.
- Remaining unknowns and appropriate investigation methods.
- Original evidence required to proceed.

Discovery must remain useful even when no authored knowledge record already addresses the objective.

The system should automate deterministic discovery and information processing while leaving interpretation, implementation judgment and experimental reasoning to the agent.

## Architectural principles

- Local-first, deterministic, inspectable and reproducible infrastructure.
- CLI-first operation.
- Independence from models, providers and agent frameworks.
- Reuse of existing infrastructure and authoritative source material.
- Separation of domain-independent infrastructure from domain-specific adapters.
- Separation of generated metadata from authored knowledge.
- Independent classification of domains and implementation mechanisms.
- Explicit evidence, provenance, applicability and uncertainty.
- Progressive disclosure and bounded retrieval.
- Cumulative knowledge without cumulative mandatory context.
- No mandatory model inference during indexing or retrieval.
- Complexity introduced only in response to demonstrated requirements.

## Engineering artifacts

Provide extensible mechanisms for discovering, generating, collecting, preserving and indexing engineering artifacts.

Support structured extraction of entities, interfaces, relationships, configuration and observations from domain-specific resources.

Preserve authoritative inputs, source identities, relevant versions, capture conditions and meaningful variants.

Generated metadata should be reproducible and directly navigable to its original source.

Do not assume that available artifacts are complete, compatible with the current environment or sufficient to establish runtime behavior.

Prioritize artifact adapters that address meaningful engineering discovery gaps.

## Knowledge representation

Represent engineering capabilities rather than merely cataloging documentation and symbols.

Knowledge records should support stable identifiers, objectives, relevant domains, candidate mechanisms, source references, supporting and contradicting evidence, applicability, validation status and known limitations.

Distinguish:

- Observations: Information directly observed in identifiable sources.
- Hypotheses: Potential interpretations or implementation approaches.
- Experiments: Reproducible investigations with recorded conditions and results.
- Findings: Conclusions supported by appropriately scoped evidence.
- Open questions: Specific unresolved issues requiring investigation.

Preserve negative and inconclusive results without generalizing them beyond their demonstrated scope.

Allow knowledge to be corrected, superseded or invalidated as new evidence becomes available.

Prefer reviewable, version-controlled knowledge records with reproducible generated indexes.

## Structured relationships

Support meaningful, evidence-bearing relationships between interfaces, implementation mechanisms, source modules, capabilities and research.

Distinguish relationships such as references, dependencies, candidate mechanisms, observed calls and validated controls.

Do not interpret a static reference as proof of execution or causality.

Introduce relationship traversal only where it improves practical discovery. Prefer bounded navigation using existing infrastructure over speculative graph systems.

## Discovery and retrieval

Combine complementary retrieval strategies where appropriate:

- Exact identifier lookup.
- Structured metadata queries.
- Lexical full-text search.
- Domain and mechanism classification.
- Alias and terminology expansion.
- Objective-oriented discovery.
- Hierarchical subsystem exploration.
- Research and evidence retrieval.
- Source-linked implementation discovery.

Return compact, ranked and actionable results.

Explain relevant matching criteria and preserve original source access.

Support unfamiliar objectives without requiring exhaustive taxonomies or pre-authored capabilities.

Preserve explicit ambiguity, uncertainty and no-result handling.

Introduce additional retrieval strategies, including optional semantic retrieval, only when evaluation establishes meaningful deficiencies in simpler approaches.

## Context engineering

Treat agent context as a constrained engineering resource.

Support bounded, task-specific context packets containing relevant findings, candidate mechanisms, implementation references, evidence, limitations and next investigation steps.

Avoid repeatedly returning global project history, unrelated information, duplicated documentation or unnecessarily large source excerpts.

Use stable identifiers, source locators, output budgets and exclusions to support progressive disclosure.

The growth of the knowledge corpus should not require proportional growth in mandatory agent context.

## Research and implementation workflows

Support reusable, source-linked investigation and implementation procedures.

Recipes should identify prerequisites, necessary evidence, investigation steps, validation criteria and common failure conditions.

The intended workflow is:

1. Understand the engineering objective.
2. Retrieve relevant existing knowledge.
3. Discover candidate interfaces and mechanisms.
4. Inspect authoritative sources.
5. Resolve uncertainty through focused investigation.
6. Implement the proposed solution.
7. Validate the result.
8. Preserve reusable knowledge.
9. Refresh affected indexes.

Permit direct source access when relevant information is already known.

Knowledge maintenance should be a natural part of engineering work without imposing disproportionate overhead.

## Indexing and maintenance

Keep generated representations reproducible from authoritative sources.

Maintain freshness tracking, content identity, source attribution and safe publication.

Evaluate incremental updates, targeted invalidation and deduplication where their benefits justify implementation.

Avoid unnecessary corpus scans and rebuilds without weakening verification guarantees.

Prevent stale or unavailable evidence from silently appearing current.

Keep maintenance costs proportional to the value of the knowledge being maintained.

## Evaluation

Treat retrieval effectiveness, agent efficiency and implementation correctness as measurable engineering properties.

Establish representative evaluation requirements before substantial changes.

Measure where practical:

- Relevance and ranking quality.
- Retrieval operations and response volume.
- Context consumption.
- Time to useful information.
- Index build and maintenance costs.
- Repeated and unsuccessful operations.
- Original source accessibility.
- Recovery of previous research.
- Unsupported claims.
- End-to-end engineering correctness.

Compare improvements against existing retrieval and ordinary targeted source exploration.

Include held-out objectives, ambiguity, negative controls and tasks requiring further investigation.

Evaluate actual agent-driven engineering tasks where feasible.

Separate measured improvements from inferred benefits.

## Delivery principles

Deliver independently useful, testable increments.

Use demonstrated engineering deficiencies to prioritize artifact adapters, retrieval improvements and new infrastructure.

Maintain persistent architectural decisions, implementation plans and compact milestone handoffs.

Avoid comprehensive infrastructure development before establishing practical usefulness.

## Success criteria

StratumKB succeeds when agents can efficiently:

- Begin with unfamiliar engineering objectives.
- Discover relevant interfaces, resources and implementation mechanisms.
- Retrieve existing research and unsuccessful approaches.
- Obtain bounded, actionable context.
- Navigate to authoritative evidence.
- Distinguish hypotheses from established behavior.
- Identify and investigate unresolved questions.
- Produce informed, testable implementations.
- Preserve discoveries for subsequent investigations.

Representative evaluations should establish meaningful improvements over existing engineering workflows or explicitly document remaining limitations.

The measure of success is not the amount of indexed information or architectural sophistication, but how effectively the system reduces the cost of reliable engineering.

**Make knowledge cumulative, not context.**

**Every investigation should make the next investigation cheaper.**
