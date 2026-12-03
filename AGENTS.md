# StratumKB — Agent Instructions

## Choose the first useful action

Read a known source or test directly when it answers the question. When you know only part of a behavior, use a bounded Stratum search to locate related contracts, contributors, tests or prior findings. Follow useful results to their originals. When a query adds no lead, narrow its terms or inspect the source directly. Apply this rule when developing Stratum itself as well as when using it on engineering work.

- **Tool development and milestones.** Read the current [handoff](planning/handoff.md), applicable acceptance criteria, implementation and tests. For changes spanning unfamiliar behavior, search for the contract you must preserve. Resume from the smallest outstanding task and stop at the authorized boundary.
- **Engineering and focused research.** Start with the project's instructions. For previously investigated questions, retrieve relevant history and evidence before repeating experiments. With an empty catalog, search indexed documentation or source. Open implementation plans only when relevant.
- **Artifact maintenance.** Check the manifest, resource availability and [artifact contract](docs/artifacts.md). Keep variants, provenance and restoration requirements explicit.

## Use the checkout's knowledge

Use the externally installed `stratum` CLI with `--knowledge-root` set to this checkout, `STRATUMKB_PROFILE=engineering`, and repository-relative evidence paths. Keep the installation virtualenv outside the checkout. Leave `STRATUMKB_SOURCE_ROOT` unset for this colocated workspace. For another project, follow the [portable workflow](docs/using-with-agents.md).

Check index freshness before the first indexed retrieval. Review missing or changed inputs, rebuild and check before relying on results. Reuse successful checks while inputs stay unchanged. Document production functions, classes and methods in source. Generate the tooling reference before the first build in a fresh checkout and after production tool changes. Check the reference separately before reuse. [Commands and configuration](docs/self-knowledge.md)

## Investigate, implement and preserve

- Use bounded results, targeted original reads and focused tests. Batch independent inspections and use deterministic scripts for bulk work. Treat retrieved context as orientation. Establish behavior with appropriate tests, diagnostics or controlled experiments.
- Extend existing local, deterministic, CLI-first infrastructure. Preserve exact lookup, domain independence and existing contracts. Keep planned capabilities distinct from implemented ones. Establish representative expectations before substantial retrieval changes. [Architecture](docs/architecture.md) and [evaluation](docs/evaluation.md)
- Keep original identity, historical provenance, target compatibility and observed behavior distinct. Record scope, uncertainty and evidence gaps. When runtime or artifacts are unavailable, finish independent work and state what remains to be verified.
- Preserve reusable mechanisms, experiments, failed approaches, retrieval gaps and actionable questions. Check related records first, stabilize sources, then update or link records under `context/knowledge/`. Create a minimal taxonomy when first needed. Generate references and validate changed records with `stratum author`. Review changed citations before repinning. Routine facts and routine edits need no research record. [Knowledge contract](docs/knowledge.md)
- Publish one coherent batch with `stratum build` and check. Serialize builds against a shared index. Never manually edit generated hashes, indexes or sidecars. Local research, authoring and index maintenance are authorized.

## Finish the task

Run focused checks during development and the documented acceptance checks at completion. Keep temporary trials separate from canonical inputs. Preserve unrelated changes and commit independently reviewable work. At milestone completion or a genuine blocker, update the handoff with implementation locations, actual validation, limitations and the next concrete task. Link detailed evidence from the handoff. Report what was verified and any remaining user-dependent checks.
