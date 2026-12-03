# Feature trials milestone

**Status:** Implemented and locally validated. See [validation](../validation.md#feature-trials-milestone) and [policy usage](../../docs/features.md).

## Objective and prerequisites

Enable reproducible comparisons of Stratum capabilities against identical source and knowledge evidence. Support full assistance, selected capabilities, and all assistance disabled.

This is an independent milestone using existing snapshot infrastructure. It does not depend on source-only trials and does not change the existing M1–M3 sequence. Before implementation, read the handoff, evaluation contract, relevant retrieval/authoring code and snapshot tests; record baseline test outcomes.

## Implementation

- Add a shared feature-policy module and versioned `context/features.json`. Missing configuration preserves existing behavior.
- Supply `full` and `off` presets. Custom JSON policies inherit `full` and override boolean switches. Reject unknown keys and invalid values.
- Provide broad layer switches and individual capabilities:

| Layer | Capabilities |
| --- | --- |
| Retrieval | Lexical search, original reads, context packets |
| Knowledge | Exact lookup, objective matching, research history |
| Authoring | Templates, references, local validation |
| Domain | CVar lookup, subsystem discovery, metadata retrieval, code links, objective routes |

- Layer switches override children. Domain availability remains constrained by the existing profile.
- Enforce switches on direct commands and internal retrieval paths. Disabled direct commands fail clearly before resource access; composite commands retain enabled contributors.
- Preserve exact lookup when objective matching is disabled. Exclude disabled history and domain contributions from packets and mixed search results, including CVar lexical results.
- Keep evidence validation, freshness, provenance, output budgets, and administrative build/check operations independent of assistance switches. Build equivalent indexes across feature arms.
- Add `context_index.py features --json` for declared/effective switches and profile availability, usable without an index.
- Exclude policy files from searchable inputs and include the shared module in generated demos.
- Add `context_snapshot.py prepare --features full|off|PATH`. Materialize the resolved policy and record its digest and selection in the trial manifest.
- Preserve existing snapshot policies when no override is supplied; otherwise default to full. Prevent environment settings from silently overriding trial policies.
- Account for policy materialization separately from candidate patches; reject patches targeting the reserved policy file. Preserve patch allowlists and verification of old manifests.
- If source-only preparation exists, reject combining it with feature selection.

## Acceptance and validation

- Default behavior passes existing regressions unchanged.
- Test presets, layer precedence, malformed policies, inspection without indexes, and direct/internal gates.
- Test exact-only retrieval, packets without authored knowledge, domain disabled, authoring disabled, and `off`.
- Verify disabled branches do not access their resources and enabled paths retain evidence safeguards and budgets.
- Verify reproducible preparation, policy tamper detection, candidate allowlists, legacy compatibility, and demos without domain modules.
- Confirm arms retain identical source and knowledge inputs apart from declared policy and reviewed implementation differences.
- Run focused tests followed by both documented regression suites.

## Documentation and completion boundary

Document policy syntax, switches, preparation examples, and feature-comparison methodology. Controls are cooperative: agents can still read files or edit policy through shell tools. Operators must record direct reads and control trial conditions.

Update the persistent handoff with implementation locations, validation, limitations, and the next concrete task. Stop at this milestone's boundary.

Agent runners, telemetry, scoring, resource hiding, and source-only trials are excluded. Passing tests establishes feature behavior, not improved agent performance.
