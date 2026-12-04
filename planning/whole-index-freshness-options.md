# Whole-index freshness during retrieval

The query-notice change is complete. Two follow-up options remain open if agents need to detect changes to unrelated inputs during retrieval.

| Option | Guarantee and cost | Estimated effort |
| --- | --- | --- |
| Opt-in full verification | Reuse `stratum check` during a requested lookup to verify current input membership and hashes. Only callers requesting verification pay for the scan. | Half to one engineering day, including tests for added, edited and deleted inputs. |
| Automatic change tracking | Watch configured input roots, including external roots, after a verified baseline. Ordinary lookups can report observed drift cheaply. Startup gaps, watcher failures and dropped events require a rescan before reporting freshness again. | Several engineering days for a prototype. Production recovery and cross-platform coverage would need separate estimates. |

Local baseline on 2026-12-03 (median of five CLI runs, including startup). On the self-KB with 67 inputs, `check` took 52 ms and `show` took 40 ms. On STALKER with 521 inputs, they took 211 ms and 42 ms respectively. These timings favor opt-in verification first if whole-index freshness becomes a recurring requirement.
