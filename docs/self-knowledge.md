# StratumKB's own knowledge base

This checkout is a colocated engineering knowledge workspace for developing
StratumKB. It reuses the existing tools and schemas; no separate checkout,
external source root or domain corpus is required.

`context/workspace.json` selects the project overview, objectives, agent
instructions, roadmap, documentation, planning, implementation and tests.
Planning documents describe intent and historical execution state; confirm
current behavior against implementation and appropriate checks. Optional
STALKER 2 implementation is searchable source, but its private artifacts are
not present or required for this workspace.

Run these commands from this checkout, setting the engineering profile for
each process so an inherited domain profile cannot change the workflow:

```sh
STRATUMKB_PROFILE=engineering python3 tools/context_index.py build
STRATUMKB_PROFILE=engineering python3 tools/context_index.py check
STRATUMKB_PROFILE=engineering python3 tools/context_index.py search engineering_files --kind source --limit 3 --chars 600
STRATUMKB_PROFILE=engineering python3 tools/context_index.py search supersession --kind doc --limit 3 --chars 600
STRATUMKB_PROFILE=engineering python3 tools/context_index.py read tools/context_paths.py --line 39 --lines 15
```

Use `check` before the first indexed reuse; reuse that result while inputs
remain unchanged. Review changed inputs and rebuild/check after a coherent
batch of source, documentation or knowledge changes. Generated indexes and
sidecars remain ignored by Git and must be rebuilt in a fresh checkout.
The configuration and future authored records are versioned.

The initial KB contains searchable originals and no authored research.
`goal`, `history` and `context` therefore have no curated results yet; use
lexical search and direct source inspection. Do not interpret a retrieval
miss as evidence that functionality is absent.

When an investigation yields a reusable mechanism, controlled result,
meaningful failure or actionable unknown, retrieve related work first and
preserve the discovery in `context/knowledge/`. Create a small taxonomy when
the first record warrants one, generate references with `context_author.py
ref`, and validate records with `context_author.py check` before publishing.
Follow [knowledge authoring](knowledge.md#authoring-workflow) for exact
schemas and evidence rules. Avoid duplicating documentation as research.

Next work: use this KB during a concrete StratumKB investigation and preserve
the first useful discovery with its actual evidence and limitations. This
setup does not begin an implementation milestone or establish retrieval
quality or agent productivity improvements.
