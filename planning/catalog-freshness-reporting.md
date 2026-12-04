# Clarify freshness reporting in catalog queries

**Decision.** Accept as a wording change. On the engineering self-KB, `stratum check` reported 66 verified source hashes. An immediately following `show finding:feature-ablation-invariants` printed “Catalog coverage unchecked. Run check to verify all inputs.” The two commands describe different checks, but the retrieval message makes a successful check sound unfinished.

`check` verifies text-index input membership and hashes, the profile, sidecars and database/manifest coupling at the time it runs. It records no verification receipt. Catalog queries check selected records and references within a read budget. A new file or an edit to an unrelated input can occur between commands without changing the published index. A later query therefore has no basis for a current whole-index freshness claim.

## Implementation

1. Replace the shared `COVERAGE` text in [context_knowledge.py](../src/stratumkb/context_knowledge.py) with “This query skips the full input scan. `stratum check` verifies index membership and hashes.” Apply the wording wherever the existing notice is emitted by `capped_output` or `packet_output`. It also reads accurately on misses, when no matching evidence was inspected.
2. Update the freshness paragraph in [retrieval.md](../docs/retrieval.md) to distinguish a point-in-time full check from the narrower checks performed during retrieval. Preserve actionable stale, missing, historical-pin and read-budget diagnostics. This change needs no persistent state, extra reads or new flags.

## Acceptance

- In a disposable workspace, run `check` then `show` as separate processes. Confirm the successful full check and the query-scope notice can be read together. Exercise `goal`, `history` and `context` paths that emit the shared notice, including a miss and a minimum-budget packet. Include the final newline in byte counts.
- Change a selected cited file after `check` and confirm retrieval still reports drift. Change an unrelated indexed input and confirm the query makes no whole-index freshness claim while the next `check` reports the stale path. Run the existing retrieval regressions and documented completion checks.
