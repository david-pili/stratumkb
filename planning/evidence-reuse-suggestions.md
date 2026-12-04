# Suggest existing evidence for a draft claim

**Decision.** Viable as an opt-in authoring query. An author should be able to find an existing observation from the behavior it describes, review its scope and original sources, then decide whether to cite its ID. A similar static observation can still leave a runtime claim unresolved.

## Observed gap

After the installed CLI verified 521 STALKER inputs, I tried two representative drafts. These are review examples, not a transcript of the author's original wording.

- “Before dispatching a CVar write, the wrapper needs a live baseline and compares the readback with the requested value.” Existing `history` found `evidence:fsr-cvar-write-path` via a capability match on “cvar write”.
- “The wrapper validates the world, dispatches a console command and compares the resulting readback against the request.” Existing `history` returned no curated history. The record summary directly discusses these steps. Its scope is static inspection and its five pins span four files. It provides no measured write result for a target build.

## Implementation plan

1. Add `stratum author suggest 'DRAFT CLAIM' [--limit N]`, default three candidates, maximum five. Accept plain text before a record exists. Read the built catalog in either profile. Require effective authoring, objective matching and research history before catalog access. Use the catalog's evidence checks independently of authoring validation or source-excerpt display.
2. Retrieve evidence records only. Reuse existing title/alias and linked-capability matches where they identify evidence. Add deterministic lexical matching against evidence summaries, using matching phrases and distinctive terms to rank plausible overlaps. Show the match reason, deduplicate IDs and break ties by stable ID. Return a clear miss for weak or absent overlap. Scope is displayed for judgment. Keep this ranking local to the new command.
3. Return each candidate's ID, summary, scope, observation mode and pin status within the existing bounded report convention. Verify only shortlisted candidates using the shared query read budget and per-file cache. Count pins independently even when they share a file. Distinguish current matches, historical mismatches, source drift since build, unresolved anchors, missing sources and unverified pins. Flag supersession and withhold stale record content. Provide the existing `show ID` follow-up when exact lookup is enabled. The author reviews the cited originals and chooses whether to reuse the ID. The command makes no edits, merges, links or promotion decisions.

## Acceptance

- Before tuning, freeze expected IDs and scope judgments for both drafts above plus an independent engineering fixture. Hold back a paraphrase, a similar claim with a different scope, and an unrelated negative control. Compare candidate ranks and misses against existing `history`. Require the motivating ID in the top three for both drafts. A broad topic match alone should not force a suggestion.
- Test mixed pin states, multiple anchors in one file, reported observations, superseded evidence, disabled features, empty catalog, stable ordering and output limits. A static record suggested for a runtime claim must carry its static scope and limitations. Verify authored files and generated indexes remain byte-identical after the query.
- Document the command beside the authoring workflow, run both regression suites and repeat the motivating lookup on the checked STALKER workspace. Evaluate evidence discovery and reviewability here. Measuring an actual reduction in duplicate records requires observing later authoring work.

Implementation references: [catalog matching and source status](../src/stratumkb/context_knowledge.py), [authoring CLI](../src/stratumkb/context_author.py), [feature policy](../docs/features.md) and [retrieval evaluation](../docs/evaluation.md).
