# StratumKB — paired research report card

**Date:** 2026-12-03 | **Objective:** STALKER 2 Lumen reflection quality and hardware ray tracing | **Assessment:** Promising, preliminary.

## Observations

| Metric | Stratum | Conventional | Reduction |
|---|---:|---:|---:|
| Total tokens | 220,076 | 610,855 | 64.0% |
| Uncached input tokens | 54,304 | 86,878 | 37.5% |
| Output tokens | 1,932 | 2,889 | 33.1% |
| Elapsed time | 68.5 s | 104.4 s | 34.4% |
| Token-usage events | 6 | 11 | 45.5% |

- Voluntary, objective-dependent use of structured retrieval, subsystem discovery, exact CVar lookup and existing research.
- More targeted implementation guidance and reuse of existing code; substantially equivalent core technical conclusion with fewer tokens and inference cycles.
- Both approaches preserved runtime uncertainty; neither validated hardware RT in-game.

## Shortcomings

- **Exploratory breadth:** Conventional research additionally identified post-process properties, Zone Kit material edits, Ray Reconstruction distinctions and more external mod evidence. Stratum may encourage premature convergence; recurrence is untested.
- **Experimental controls:** Different working directories, goal-mode instructions, clarification requirements and catalog-write restrictions. Only one run per condition; elapsed time may include user wait time.
- **Cost attribution:** Token totals include cached input; 64% fewer tokens does not imply 64% lower monetary cost. Savings cannot be attributed exclusively to Stratum.
- **Coverage:** Knowledge authoring, cumulative learning benefits and generalization across objectives remain unmeasured.

## Verdict / next step

Retain the architecture and current agent guidance. Repeat matched, read-only trials with identical prompts, workspace, model settings and goal mode; measure token usage, elapsed time, evidence quality and discovery breadth. Treat this as a naturalistic paired evaluation, not a controlled benchmark.

**Basis:** Prior comparison of Codex rollouts `01-19-39` (Stratum) and `01-28-58` (conventional); figures carried forward from that assessment, not independently recalculated for this report.
