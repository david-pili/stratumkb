# STALKER 2 modding — Agent instructions

## Research and implementation

This workspace maintains STALKER 2 research, game metadata and UE4SS references. The configured mod checkout owns implementation, tests and releases. Follow the applicable mod instructions for implementation work.

Choose the first useful action. Read known source locations directly when sufficient. For unfamiliar objectives, retrieve previous research and relevant interfaces before repeating investigations.

- Run `stratum check` before relying on indexed results. If inputs are stale, review the diagnostics and rebuild when authorized; otherwise inspect originals directly. Reuse a successful check while inputs remain unchanged.
- Use `stratum goal` or `stratum context` to discover mechanisms, `stratum history` and `stratum show` to recover prior research, and `stratum search` for targeted source and documentation retrieval. See [domain retrieval](context/README.md) for CVar and metadata operations.
- Follow relevant results to original evidence. Prefer bounded retrieval and targeted reads over entire dumps, inventories or reference collections. A retrieval miss does not establish absence.
- Extend existing mod mechanisms where appropriate. Verify installed API availability, game-thread requirements and target-build behavior independently of static references. Establish restoration before changing runtime state.

Keep original identity, capture provenance, target build and runtime behavior distinct. Do not claim in-game validation from captured metadata, static inspection or offline tests.

## Knowledge environment

Stratum is a local knowledge workbench that provides indexed access to project resources and accumulated engineering research.

It provides two complementary sources of information:

- **Indexed resources** — Searchable source code, documentation, captured metadata and reference artifacts.
- **Authored knowledge** — Previous investigations, capabilities, evidence, experimental results and unresolved questions.

Authored knowledge provides a starting point for research rather than a substitute for original evidence. Records may describe candidate mechanisms, established behavior or unsuccessful approaches under specific conditions.

Stratum supports progressive disclosure. Discover relevant knowledge first, expand individual records as needed and inspect original evidence when necessary.

### Interface overview

| Command | Purpose |
| --- | --- |
| `stratum goal` | Discover mechanisms and research relevant to an engineering objective |
| `stratum context` | Retrieve a bounded packet of relevant knowledge |
| `stratum history` | Recover previous investigations and their outcomes |
| `stratum search` | Search indexed source material and documentation |
| `stratum show` | Inspect an individual knowledge record |
| `stratum author` | Preserve and validate reusable research |
| `stratum check` | Verify index freshness |

Use command-specific `--help` for arguments and additional options. Domain-specific operations are documented in `context/README.md`.

## Knowledge maintenance

Preserve reusable discoveries and unsuccessful investigations when the task permits. Check related records before creating new ones; routine source facts and routine edits need no authored record.

Follow the [research record guide](context/knowledge/README.md). Pin original evidence, preserve uncertainty and review changed citations before repinning. Validate changed records with `stratum author check`, then publish a coherent batch with `stratum build` and `stratum check`. Refresh indexes after covered source changes when authorized. Serialize builds and never edit generated indexes, manifests or hashes manually.

Respect the effective workspace feature policy (`stratum features --json`). When assistance is disabled, use the permitted originals directly. Read-only research does not authorize knowledge edits, index rebuilds, implementation or runtime experiments.

Corpus maintenance requires explicit authorization. See the [corpus guide](reference/game-metadata/stalker2/README.md) for capture identity and maintenance requirements. Corpus hardening remains paused.

## Completion

Run focused checks appropriate to the requested task. Preserve unrelated changes and keep temporary trials separate from canonical evidence. Report findings or changes, supporting evidence, actual validation and remaining uncertainty. If runtime checks are blocked, preserve the next concrete check and restoration requirements in the relevant research record or mod handoff.
