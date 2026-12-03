# StratumKB — Roadmap

High-level directions, not scheduled milestones. See [implementation plan](planning/implementation.md) for the immediate sequence and [handoff](planning/handoff.md) to resume. Checkboxes summarize capabilities, not complete domain generalization or measured productivity.


StratumKB aims to reduce the cost of acquiring, retrieving and applying engineering knowledge through deterministic tooling, structured discovery and persistent, evidence-grounded research.

## Core Infrastructure

- [x] Establish deterministic, local-first indexing and retrieval.
- [x] Establish structured knowledge schemas and a unified retrieval CLI.
- [x] Provide reproducible demonstration workspace initialization.
- [ ] Separate domain-independent infrastructure from domain-specific adapters.
- [ ] Establish configurable workspace, source and adapter interfaces.
- [ ] Support incremental indexing, maintenance and knowledge portability.

## Engineering Artifact Generation

- [x] Establish artifact consolidation, validation and provenance preservation.
- [ ] Develop a framework for discovering, generating and collecting research artifacts from engineering projects.
- [ ] Define extensible generation recipes with prerequisites, inputs, outputs and validation.
- [ ] Support automated, manual and runtime-dependent artifact generation.
- [ ] Extend artifact lifecycle management across builds and capture sessions.
- [ ] Use UE4SS dumps and generated SDKs as the initial artifact generation implementation.
- [ ] Extend to compiler metadata, symbol tables, dependency graphs, API definitions and other engineering resources.

## Knowledge and Discovery

- [x] Establish structured metadata extraction and exact source resolution.
- [x] Implement objective-oriented and hierarchical subsystem discovery.
- [x] Connect engineering interfaces, source code and accumulated research.
- [x] Provide knowledge record authoring, source-reference construction and validation.
- [ ] Expand metadata relationships and implementation cross-referencing.
- [ ] Improve discovery across unfamiliar subsystems and implementation mechanisms.
- [ ] Expand reusable implementation patterns and investigation procedures.

## Behavioral Research

- [ ] Integrate runtime observations and execution traces with static metadata.
- [ ] Support targeted diagnostic generation and controlled experimentation.
- [ ] Investigate program behavior through bytecode and static analysis.
- [ ] Support cross-build comparison and implementation compatibility analysis.

## Agent Efficiency

- [x] Implement progressive disclosure and bounded task-specific context generation.
- [x] Establish persistent, evidence-grounded research records.
- [x] Maintain independence from specific models, providers and agent frameworks.
- [ ] Further reduce redundant tool calls, source inspection and repeated investigation.
- [ ] Generalize efficient research and implementation workflows across engineering domains.

## Evaluation

- [x] Establish reproducible retrieval evaluation and regression testing foundations.
- [x] Support isolated evaluation workspaces with pinned source and knowledge snapshots.
- [ ] Integrate agent context, tool usage and execution telemetry.
- [ ] Evaluate end-to-end implementation efficiency and correctness.
- [ ] Use observed research deficiencies to drive further development.

## Domain Expansion

- [x] Establish Unreal Engine and UE4SS as the initial proving ground.
- [ ] Extract and mature the Unreal Engine domain adapter.
- [x] Document current domain boundaries and intended artifact generation lifecycle.
- [ ] Validate the architecture against additional engineering domains.

## Distribution

- [x] Establish automated regression tests and continuous integration configuration.
- [x] Provide an open-source license and synthetic demonstration fixtures.
- [x] Separate distributable infrastructure from proprietary research artifacts.
- [x] Establish installable local wheel/source packages and an external-virtualenv CLI.
- [ ] Establish published release infrastructure.
- [x] Establish architecture, workflow documentation and implementation planning.
- [ ] Expand generic examples beyond the synthetic queue where demonstrated requirements justify them.

## Guiding Principles

- Move deterministic work outside the language model.
- Make knowledge cumulative, not context.
- Preserve original evidence and distinguish discovery from validation.
- Optimize total engineering cost rather than isolated metrics.
- Introduce complexity only when demonstrated requirements justify it.

**Every investigation should make the next investigation cheaper.**

[MIT license](LICENSE)
