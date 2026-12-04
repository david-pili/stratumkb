# Feature comparisons

Feature policy controls cooperative StratumKB assistance for reproducible trials.
It changes query and authoring behavior without changing the evidence corpus or
administrative index construction. Missing `context/features.json` means full
assistance. Policies have no environment-variable override.

## Policy syntax and inspection

The workspace file uses schema version 1. Custom policies inherit `full` and
override boolean switches; unknown fields, switches, versions and nonbooleans
fail. For example:

```json
{
  "schema_version": 1,
  "switches": {
    "objective_matching": false,
    "research_history": false,
    "domain": false
  }
}
```

`full` sets every declared switch to true; `off` sets every switch to false.
A false layer overrides all its children, including explicitly true children.
Domain availability additionally requires the existing Unreal Engine profile at CLI
and composite-query dispatch. Explicit adapter library APIs retain their existing
root-based calling convention and enforce policy switches themselves.

| Layer switch | Child switches | Operations |
| --- | --- | --- |
| `retrieval` | `lexical_search`, `original_reads`, `context_packets` | `search`, `read`, `context` |
| `knowledge` | `exact_lookup`, `objective_matching`, `research_history` | `show` and exact-ID matching; title/alias matching; `history` and research contributions |
| `authoring` | `templates`, `references`, `local_validation` | `types`/`schema`/`template`, `ref`, focused authoring `check` |
| `domain` | `cvar_lookup`, `subsystem_discovery`, `metadata_retrieval`, `code_links`, `objective_routes` | `cvar`, `subsystem`, metadata search/detail/resolve, `metadata-code`, optional objective routing |

```sh
STRATUMKB_PROFILE=engineering stratum features --json
```

Inspection reports declared switches, profile availability and effective
switches without an index. Disabled direct operations fail before opening their
resources. Composite `goal`/`context` queries retain enabled contributors. Exact
IDs still work when objective matching is disabled. Disabling history removes
research matches, linked history prose and history lexical hits; disabling CVars
removes CVar lexical hits before search pagination. Domain routes require their
contributing capability (and lexical search for CVar FTS candidates).

`context` can run with the knowledge layer disabled; it does not open the catalog
in that configuration. With no remaining domain contributor it returns bounded
no-knowledge guidance. Engineering packets retain their existing behavior: they
do not automatically search original source or synthesize an answer from FTS.

Evidence verification, historical-pin warnings, freshness, provenance and byte
budgets remain active on enabled results. Supporting evidence may still be read
to validate a capability even when history assistance is disabled. Policy is not
a switch for evidence integrity. Generic `build`/`check` and domain
`metadata-build`/`metadata-check` remain available under `off`; authoring's local
`check` is separately gated. Builds use the same inputs and produce equivalent
indexes across feature arms. Policy is excluded from searchable input discovery.

Structured reference construction with `author ref --cvar NAME` requires both
`references` and `cvar_lookup`, plus the Unreal Engine profile at CLI dispatch.

## Prepare arms

Use the [snapshot workflow](evaluation.md) to freeze source and knowledge once,
then prepare independent arms:

```sh
stratum snapshot prepare ./snapshot ./full --features full
stratum snapshot prepare ./snapshot ./off --features off
stratum snapshot prepare ./snapshot ./selected --features ./policy.json
stratum snapshot verify ./selected
```

Preparation materializes a complete resolved `context/features.json`. Without
`--features`, it preserves the snapshot's declared policy (resolving unspecified
switches to full), or defaults to full when absent. The manifest records the
selection, policy SHA-256 and materialization changes separately from reviewed
candidate implementation changes. Candidate patches cannot target the reserved
policy path, even with an allowlist. Old schema-1 manifests remain verifiable. Preparation checks that feature-aware
trial tools report the materialized declarations. Pre-feature tool revisions can
still prepare full assistance; selected/off policies require a reviewed tool patch
when that revision lacks policy support.
Source-only preparation is not implemented by this milestone.

Compare the manifests' source and knowledge inventories: only policy and reviewed
implementation differences should differ; generated indexes should be identical
for policy-only arms. Use the same source snapshot, prompt, settings, tool access
and runtime conditions. Hold grading materials and other arms outside the agent's
visible workspace. Record direct reads as well as tool calls. The controls are
cooperative: shell tools can still read originals or edit policy. Operators own
isolation, compliance and recording trial conditions.

Passing feature regressions establishes behavior and starting evidence identity.
It does not establish lower token usage, better agent outcomes or improved
productivity. Agent runners, telemetry, scoring and resource hiding are outside
this milestone.
