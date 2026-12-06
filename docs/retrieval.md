# Retrieval

This guide describes the implemented CLI in `src/stratumkb/context_index.py`. Run the installed `stratum` command from any directory, selecting project data with `--knowledge-root PATH` (before or after the subcommand) or the absolute `STRATUMKB_KNOWLEDGE_ROOT` environment variable. The CLI never infers a workspace from its installation or current directory. Start with the [README demo](../README.md#try-it). Generic and domain operations have different availability.

[Feature policies](features.md) can disable assistance capabilities. Inspect them
with `stratum features --json`, including before building
an index. Missing policy configuration preserves the behavior documented below.

## Generic operations

Commands below follow `stratum`. Text/catalog queries require `build`; run `check` before relying on an index after input changes.

| Operation | Purpose and arguments | Output and use |
| --- | --- | --- |
| `build [--changed]` | Discover configured inputs and validate records; `--changed` incrementally re-indexes added, modified, or deleted inputs when compatible (falling back to a full build) | Counts; publishes text index, catalog and sidecars |
| `check [--exit-zero-on-stale\|--warn-only]` | Verify generation, sidecars, input membership and hashes | `Fresh` or `STALE`; stale exits nonzero (`1`) unless `--exit-zero-on-stale` / `--warn-only` is set (which still fails on missing index or config errors); rebuild after reviewing changes |
| `search QUERY [--kind source] [--limit 5] [--chars 850] [--path PREFIX] [--files-only \| --compact \| --context-lines N] [--refresh]` | Lexical search; kind optional: `source`, `doc`, `notes` (plus `cvar` in `unreal-engine`); limit 1–30, chars 80–6000, `--path` non-empty prefix filter, `--context-lines` 0–50, `--refresh` runs `build --changed` first | Default: ranked chunks with paths, starting lines and snippets (`chars` limits each excerpt); `--files-only`: deduplicated paths; `--compact`: single-line `path:line [kind] summary`; `--context-lines`: numbered surrounding lines |
| `read PATH --line 1 --lines 45` | Read original text; line positive, lines 1–200 | Numbered lines; at most 2 MiB input; no index required, but indexed external files are checked for drift when an index exists |
| `goal QUERY --limit 3` | Discover authored records by exact ID, title or alias phrases; limit 1–5 | Ranked IDs, match reasons, scope, validation and evidence directions |
| `show ID [--target-build LABEL] [--full \| --max-bytes BYTES]` | Exact catalog lookup; build optional; `--full` disables the 2,500-byte cap; `--max-bytes` sets a custom UTF-8 cap (`>= 256`) | Record detail, evidence and source locators; missing or wrong-prefix IDs suggest matching catalog IDs (`Did you mean ...?`) when permitted by policy and still exit 0 |
| `show evidence:ID --sources --budget 2500` | Expand this evidence record’s direct pinned originals in authored order | Numbered passages, pin and boundary status; 256–16384 UTF-8 bytes including the final newline |
| `show evidence:ID --source N --budget 2500` | Inspect one source by its one-based authored index | Spends the passage budget on that original; does not repeat the full record |
| `history QUERY --limit 3 --target-build LABEL` | Retrieve observations, experiments, findings and questions, including linked evidence | Conditions, outcomes, supersession and conflict warnings; same matching limitations as `goal` |
| `context QUERY --budget 2500 --exclude ID` | Task packet; budget 256–16384 UTF-8 bytes; repeat `--exclude` or pass multiple IDs | Complete entries fitted to budget, deduplicated locators, exclusion/omission counts and follow-up routes |

`goal`, ordinary `show` and `history` cap reports at 2,500 bytes by default; detail can be omitted. Pass `show ID --full` to print the complete record (all `sources`, `routes`, `originals`, `evidence`, `implementation`, and `cvars`) without truncation, or `show ID --max-bytes N` (`N >= 256`, no 16,384 ceiling) for a custom UTF-8 cap; both conflict with `--sources` and `--source`. If an ID passed to `show` is missing or omits/uses the wrong type prefix (for example `foo-bar` instead of `evidence:foo-bar`), `show` suggests matching catalog IDs (`Did you mean ...?`) while respecting `research_history` policy and exiting `0`. `context` defaults to a 2,500-byte budget and includes the final newline in its packet budget when records exist. Empty catalogs return a short guidance string instead. None of these byte limits is a model-token limit.

Search extracts qualified identifier and word terms (`\w+(?:(?:[.:]+|->)\w+)*`), quotes each term as an FTS5 phrase, joins multiple terms with `AND`, and ignores stray punctuation instead of exposing arbitrary FTS query syntax. Dotted, colon-scoped, and arrow identifiers such as `benchUi.recent`, `CvarStore::recordRecent`, `service:onRecord`, and `journal.entries` match as adjacent-token phrases without failing on punctuation. Ranking uses SQLite BM25 and stable path/line tie breaks; `--path PREFIX` filters logical paths by exact case-sensitive prefix in SQL before `--limit` (rejecting empty prefixes). `--files-only`, `--compact`, and `--context-lines N` (`0..50`) are mutually exclusive output modes: `--files-only` emits deduplicated matching paths up to `--limit`, `--compact` emits single-line `path:match_line [kind] summary` entries (capped at `min(chars, 160)`), and `--context-lines N` renders numbered surrounding lines around the matched line within the chunk. All search modes verify indexed external paths against their recorded hashes before emitting paths or excerpts. Source symbol maps recognize simple Python, Lua, and C/C++ struct/class declarations heuristically; they are not language-server indexes or generic exact symbol resolvers. Use `search` to locate a symbol, then inspect it. Exact authored lookup is `show`; exact CVar lookup is optional profile functionality.

## From an unfamiliar objective to evidence

1. Try `goal 'retry policy'`. Matching uses exact IDs, title/alias phrases, then qualifying adjacent terms. Generic matching does not search arbitrary record summaries or infer intent from all indexed text.
2. With no curated match, use `search backoff --kind doc`, then `search retry_delay --kind source`. Fewer concrete terms help because lexical terms are conjunctive.
3. Use returned path and line with `read source/src/retry.py --line 1 --lines 40`. Inspect callers with targeted source search where needed.
4. Follow a record with `show evidence:retry-policy` or `history 'retry policy'`; request `context 'retry policy' --budget 1800` for orientation after authoring the example in [knowledge](knowledge.md#valid-examples).
5. Treat missing research as a reason for a focused investigation. Preserve reusable results and rebuild only after sources and records stabilize.

The initial demo contains text and taxonomy but no authored evidence/capability. Its `goal` and `context` correctly report no curated match. These commands do not search source automatically in engineering mode. A no-result response establishes only the limits of that query and indexed coverage. Use direct `rg` on known original sources when it is cheaper.

## Optional Unreal Engine operations

These commands register only with `STRATUMKB_PROFILE=unreal-engine`. [Setup and inputs](../examples/unreal-engine.md) are required; the real corpus is not in this repository. The examples below describe verified CLI forms and synthetic regression behavior, not a locally reproduced game investigation.

| Operation | Relevant arguments | Output and appropriate use |
| --- | --- | --- |
| `cvar r.Nanite.Test` | Exact, case-insensitive cache name | Value, origin marker, help and source line; missing exact name exits with guidance |
| `subsystem nanite` | `--group SELECTOR`, `--role ROLE`, `--limit 1..10`, `--offset N` | Namespace-derived hierarchy, counts, representatives and candidates; offset pages groups, not all candidate rows |
| `metadata-build` | No query args | Extracts selected JMAP/object originals into a separate metadata generation |
| `metadata-check` | No query args | Deep verification identity and original-record counts |
| `metadata-search QUERY` | Query optional when selecting class membership; `--capture`, `--lane definition\|instance`, `--kind`, `--class` | Bounded names/structured matches and stable IDs to resolve next; definition is default |
| `metadata-detail ID` | `--capture`, `--offset N` | Checksummed projected payload and pagination; offset is a character position in canonical JSON |
| `metadata-resolve ID` | Same selection and pagination | Also hashes original bytes and independently re-extracts the selected record |
| `metadata-code ID` | Optional `--capture` | Literal references from a fixed Lua allowlist, or absence/unsupported guidance |

`--class` requires `--lane instance`. Definition search defaults to classes, functions, structs, enums and packages; select `--kind property` explicitly for properties. Capture choices are `clean-menu`, `clean-ingame`, `modded-ingame`. Multiple records for one ID require `--capture`; use IDs returned by search rather than inventing addresses. Metadata reports are bounded to 2,500 bytes. Definitions and instances occupy separate lanes; class membership is capture-scoped. Metadata search ranks exact qualified/short paths ahead of broader name matches; no match does not prove absence from an installed build.

Subsystem entry points currently cover Lumen, Nanite, virtual shadow maps, texture/world streaming, volumetric fog and temporal upscaling. Roles are `feature`, `quality`, `performance`, `resource`, `debug`, `observation`, `unknown`. These are heuristic intent labels, not mutability flags or measured performance effects. Narrow with returned group selectors before paging.

Optional objective routing recognizes a bounded set of concept combinations and known aliases. It can request disambiguation (for example vegetation sound versus rendering), suggest subsystem exploration or return metadata leads without authored knowledge. It is neither general semantic retrieval nor evidence of API availability. `metadata-code` detects selected literal API calls/path assignments, not computed references, call graphs or runtime execution. Verify installed API contracts and thread context independently.

## Freshness and evidence scope

`check` verifies text-index input membership and hashes, the profile, sidecars and database/manifest coupling at the time it runs. It records no verification receipt; later queries cannot establish current whole-index freshness. External source excerpts are withheld when freshness cannot be verified. Local FTS excerpts and CVar exact lookup do not independently rehash all originals. Catalog queries check selected record/reference state within a read budget and state that the query skips the full input scan. A new or changed unrelated input can remain undetected until the next `check`. Historical pinned hashes and present-file hashes remain distinct.

Metadata queries use stat drift checks and projection payload checksums without hashing all original artifacts. Same-size, same-mtime changes need `metadata-check` or `metadata-resolve` to detect. Deep resolution proves the selected captured record, not live state, completeness, causality or target-build compatibility. Unavailable originals remain a verification gap even when an old projection exists.

Serialize builds; `build` and `build --changed` take an exclusive per-workspace lock in the system temporary directory (leaving no lockfiles inside `context/`). `build --changed` safely falls back to a full build whenever the index, manifest, format version, profile, or sidecars are missing or incompatible. Review changed sources, run the appropriate build/check pair (or `check --exit-zero-on-stale` / `--warn-only` for non-blocking diagnostics), and retry the bounded query. Do not repair an index manually. See [publication contracts](architecture.md#construction-and-publication) and [artifact maintenance](artifacts.md#maintenance-and-availability).

## Inspecting pinned evidence

Use `show evidence:ID --sources` to follow the evidence record’s own pins, or
`show evidence:ID --source 4 --budget 6000` to inspect a later reference directly.
The default is 2,500 UTF-8 bytes. `--sources` and `--source` conflict; `--budget`
on ordinary `show`, non-evidence IDs and out-of-range source numbers are rejected.
Expansion requires `exact_lookup`, `research_history` and `original_reads` at both
the CLI and callable query boundary. It does not traverse supporting records.

All-sources output retains the observation mode (including reported), summary
and scope. Each passage identifies its authored source number, logical path,
literal anchor, current line range and pin status. A stale record or taxonomy
cannot supply trusted selectors. Each selected original is read once into a
query-local buffer shared by hashing, literal anchor resolution and rendering;
two anchors in one file share that buffer and the aggregate 2 MiB read allowance.
Post-build drift and historical pin mismatches after rebuild withhold the text.
Review the inputs, build and check before reuse; historical pins are preserved.
Missing, unreadable, oversized, undecodable and unresolved originals produce
individual diagnostics while other selected references remain eligible.

A uniquely resolved anchor always supports a labeled context window. Named Lua
functions can resolve a unit boundary, including nested blocks and
callbacks. The resolved unit and line range are separate from the displayed
passage status: clipped text is explicitly labeled incomplete, even when the
function boundary is known. The conservative lexer scans prior context and ignores strings and
comments, including long brackets. Uncertain lexical or block state falls back
to anchor context with a reason. This is a boundary recognizer, not a Lua syntax
validator or claim grader; other languages and interior anchors use context.

The output budget includes metadata, numbered lines, notices, separators and
the final newline. Each reference gets a preview opportunity before remaining
space goes to complete passages that fit. Small budgets return omission guidance.
Oversized paths, anchors and lines are explicitly truncated for display; they
are not offered as executable commands. Follow the copyable `stratum show evidence:ID --source N --budget 16384`
continuation for a focused larger budget, or use the full original locator with numbered `read`
for remaining lines (at most 200 per read). At the maximum expansion budget,
long passages can still require `read`. Ordinary `show` keeps its existing cap.
