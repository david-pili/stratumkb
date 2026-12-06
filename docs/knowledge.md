# Knowledge

Run `stratum author schema finding` to retrieve a standalone JSON Schema for the type you are creating. Supported selections are `capability`, `evidence`, `experiment`, `finding`, `question` and `taxonomy`. This command requires no index and uses the `templates` feature switch. Associate the returned schema through editor or validator configuration. Authored records accept exactly their documented fields, so adding a `$schema` field to a record fails Stratum validation.

Use `stratum author ref` to construct source references and `stratum author check` to validate records against originals and linked records. Runtime checks additionally enforce path containment, anchor uniqueness, source availability and size, pins, taxonomy membership, linked-ID uniqueness, supersession and evidence promotion. Full `build`/`check` remains necessary for catalog publication and freshness. Printable text follows Python's `str.isprintable()` in the runtime; the schema rejects whitespace-only text and control characters but requires runtime validation for the full Unicode rule.

## Types and taxonomy

Place records directly in `context/knowledge/` for focused authoring checks. Full builds recursively discover JSON there. `taxonomy.json` contains exactly `schema_version`, `domains`, `mechanisms`; each facet list is nonempty, with unique `{id, label}` objects. IDs are lowercase alphanumeric slugs separated by hyphens. Domain and mechanism lists are independent classifications, not a coupled hierarchy.

Every record requires `schema_version: 1`, `id`, `title`, `summary`, `scope`. IDs are `TYPE:slug`, globally unique within the catalog. Required strings are nonempty printable text. Unknown fields fail validation. Lists are nonempty unless stated otherwise.

| Type | Required fields beyond common fields | Optional fields and semantics |
| --- | --- | --- |
| `capability` | `domains`, `mechanisms`, `aliases`, `validation`, `evidence` | `implementation`, `cvars`; validation is `hypothetical` or `static_observed`; aliases must be nonempty |
| `evidence` | `kind: observation`, `mode: static` or `reported`, `sources` | `aliases`, `artifact`, `supersedes`; sources are pinned text references |
| `experiment` | `claim`, `target`, `build`, `procedure`, `conditions`, `result`, `outcome`, `originals` | `aliases`, `supersedes`, `controls`, `restoration`; originals are pinned; outcome is `positive`, `negative` or `inconclusive` |
| `finding` | `claim`, `target`, `build`, `validation`, `evidence` | `aliases`, `supersedes`; evidence is a list of experiment/evidence IDs |
| `question` | `next_check`, `routes` | `aliases`, `supersedes`; routes are unpinned source leads |

`target` and `build` are required on experiments/findings but may be null. Unknown is preferable to invented compatibility. Procedures and conditions are lists of strings. Negative experiments require nonempty `controls`; positive/inconclusive experiments may omit controls or use an empty list. Record restoration steps when an experiment changes its environment.

A hypothesis is a `hypothetical` capability or an explicitly unresolved question; there is no `hypothesis` record type. An observation records source-visible information, with `reported` separating indirect accounts from static originals. An experiment records a reproducible procedure and scoped result. A finding promotes evidence only under the rules below. A question states a specific next investigation rather than implying a known capability.

## Evidence and promotion

Capability evidence links have exactly `{id, role}`, with role `support`, `contradiction` or `context`, and unique evidence IDs. All links resolve to evidence records. Supporting evidence must have mode `static`; `static_observed` requires at least one such support. Contradiction links preserve contrary evidence rather than deleting it. `implementation` is an optional, possibly empty list of unpinned leads. `cvars` is an optional nonempty list of unique exact names validated against the domain cache; it is not generic engineering functionality.

`cvars` requires the Unreal Engine profile, including when the supplied list is empty or malformed. Engineering builds and focused authoring checks reject it with a record-qualified `capability field 'cvars' requires the unreal-engine profile` diagnostic before any cache or CVar-table access. In Unreal mode, names must match the cache exactly and case-sensitively. Local checks decode selected cache rows with the same rules as indexing; unrelated malformed cache rows are left for the full build to reject. Cached values remain snapshot guidance, not live observations.

Finding validation is one of `supported`, `runtime_observed`, `experimentally_validated`, `contradicted_under_conditions`. Experiment evidence must match the finding's `claim`, `scope`, `target`, `build` exactly and have a positive outcome, except `contradicted_under_conditions`, which requires negative evidence. Static evidence supports only `supported`: finding claim equals evidence summary, scope matches, mode is static, and target/build are null. Reported evidence cannot establish these promotions. Schema acceptance cannot establish that an experiment actually ran or that its controls were adequate; independently inspect originals and procedure.

Opposing, current experiments with the same recorded research scope and condition set produce conflict warnings. Null target/build leaves comparability uncertain. Literal `--target-build` matching is an applicability hint, not compatibility verification.

History records may `supersedes: [{"id": "question:old", "reason": "Resolved under recorded conditions"}]`. Targets must exist and be history types; multiple successors and cycles are rejected. Supersession is explicit history, not deletion or automatic invalidation of every downstream claim. Changed originals, stale records and superseded support trigger review warnings. There is no general `invalidated` flag or dependency invalidation engine; preserve a correction/contrary result and reasoned supersession within the supported schema.

## References and validity

Pinned source objects have exactly `path`, `anchor`, `sha256`; unpinned objects have exactly `path`, `anchor`. Paths follow [workspace rules](architecture.md#configuration-and-extension). Anchors are unique literal substrings, normalized for BOM and line endings during location. Hashes pin the entire original byte stream, not the anchor alone. A text citation must use an allowed suffix and fit the 2 MiB read limit; supported index suffixes are broader than citation suffixes.

`stratum author ref PATH ANCHOR` computes a pin and reports its line after checking uniqueness. `--unpinned` creates a route or implementation lead. Use `stratum author ref --batch` (mutually exclusive with `PATH`, `ANCHOR`, and `--cvar`; compatible with `--unpinned`) to resolve multiple tab-delimited lines from standard input (`PATH<tab>ANCHOR` or `PATH<tab>ANCHOR<tab>MODE`, where `MODE` is `pinned`/`--pinned` or `unpinned`/`--unpinned`). Blank lines are skipped, repeated citations to the same file share a single read/hash pass, every invalid line is reported with its 1-based line number before exiting `1`, and valid input emits a JSON `sources` array to stdout with a `Resolved N reference(s).` count on stderr. Do not hand-generate hashes or copy a current hash over a stale pin without reviewing the evidence. During catalog build, historical pinned hash mismatch can remain represented; focused strict checks reject stale selected references. Generated catalog fields such as resolved line and build-time hash are not authored fields.

With the Unreal Engine profile, `stratum author ref --cvar r.TSR.History.ScreenPercentage` resolves the exact, case-sensitive name in the original CVar cache without an index. The adapter selects a unique printable literal field from that row, preferring the name then cached help, and verifies the original file hash before returning the same pinned reference shape. This handles names repeated in help or longer names. Duplicate exact rows, missing names and rows without a unique printable field produce diagnostics. `--unpinned` is also supported. This form requires both the `references` and `cvar_lookup` feature switches. The reference identifies cached source evidence; live values and engine behavior still require their own checks.

## Valid examples

These records work with the initial demo taxonomy and documentation. Save each fenced JSON under the indicated path in the demo knowledge checkout. The question is independently valid; the capability requires the observation. No placeholder digest is needed because the observation cites a stable original fixture whose hash is shown below.

`context/knowledge/retry-policy.json`:

```json
{"schema_version":1,"id":"evidence:retry-policy","title":"Retry policy observation","summary":"The policy documents bounded retries.","scope":"Synthetic demo documentation only; runtime unverified.","kind":"observation","mode":"static","sources":[{"path":"docs/retry-policy.md","anchor":"# Job retry policy","sha256":"5bb20bdb7ca4a8de3986c6a712f7983535307b75164180f60cb2cf68a83eefb4"}]}
```

`context/knowledge/bounded-retries.json`:

```json
{"schema_version":1,"id":"capability:bounded-retries","title":"Bounded retries","summary":"Locate the documented retry policy.","scope":"Synthetic demo documentation only; runtime unverified.","domains":["reliability"],"mechanisms":["retry"],"aliases":["retry policy"],"validation":"static_observed","evidence":[{"id":"evidence:retry-policy","role":"support"}]}
```

`context/knowledge/retry-runtime.json`:

```json
{"schema_version":1,"id":"question:retry-runtime","title":"Retry runtime behavior","summary":"Check the helper against policy conditions.","scope":"Synthetic demo only.","next_check":"Run controlled helper inputs and preserve output before making a runtime claim.","routes":[{"path":"source/src/retry.py","anchor":"def retry_delay"}]}
```

The exact fixture hash is only valid for unchanged demo documentation; use `ref` for your own files. Full experiment/finding drafts come from `template`; their empty placeholders are intentionally invalid until supported content is supplied.

## Authoring workflow

1. Retrieve related records with `goal` and `history`. Preserve reusable mechanisms, controlled observations, negative/inconclusive results, limitations and actionable unknowns. Ordinary source facts, mechanically extractable inventories and routine checks rarely justify new records.
2. Stabilize source files and scope first. Run `stratum author types` to list record types, `stratum author schema finding` for the field rules, or `stratum author template finding finding:retry-result` for a draft. Fill placeholders without adding unsupported fields.
3. Construct references with `stratum author ref source/src/retry.py 'def retry_delay'`, or pipe `PATH<tab>ANCHOR` lines to `stratum author ref --batch` to generate a JSON array of citations. Capture originals for experiments before authoring findings.
4. Run `stratum author check` with no path arguments to validate `taxonomy.json` and all JSON record files directly under `context/knowledge/`, or pass explicit record paths such as `stratum author check context/knowledge/bounded-retries.json context/knowledge/retry-runtime.json`. This validates selected records and their forward evidence/supersession links in memory, and strictly checks selected references without publishing. It does not prove whole-catalog consistency or strictly check every linked record's historical pins.
5. Review the claim against originals, then run `stratum build` and `stratum check` once for the coherent batch. Inspect `show capability:bounded-retries` and its evidence. Commit authored inputs, not generated projections.

Keep evaluation-generated knowledge in the isolated trial until comparison is complete. Never weaken schema requirements to publish a speculative result.
