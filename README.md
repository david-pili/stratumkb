# StratumKB

StratumKB is a local toolset for searching source-linked modding knowledge, authoring evidence records, and preparing repeatable agent evaluations. It ships with synthetic examples. It uses Git and Python 3.12 or newer with SQLite FTS5 on Linux.

## Run the demo

```sh
python3 tools/context_demo.py ./demo
cd demo/stalker2-knowledge
export STALKER2_MODS_ROOT="$(cd ../stalker2-mods && pwd -P)"
python3 tools/context_index.py check
python3 tools/context_index.py cvar r.Demo.Visibility
python3 tools/context_index.py search demo_visibility --kind source
python3 tools/context_author.py ref projects/FSRControlPanel/demo.lua 'local function demo_visibility'
```

Choose a new destination each time. The demo creates two sibling Git repositories and builds the text index. Its inputs are committed so they can also be used with the [snapshot evaluation workflow](docs/evaluation.md).

`context_index.py --help` lists retrieval commands. `context_author.py template` emits a record draft and `context_author.py check` validates selected records and source anchors. Cached values describe the supplied snapshot. Installed-build availability and runtime behavior require separate evidence.

## Use local inputs

Use a disposable copy of your local knowledge data and a sibling mod checkout. Keep the original file layout, since evidence records cite workspace-relative paths. From the StratumKB checkout, copy the tooling into the disposable knowledge workspace before building. This supports testing one tooling revision against the same private inputs without copying those inputs into StratumKB.

```sh
tooling="$(pwd -P)"
cd /path/to/disposable/stalker2-knowledge
mkdir -p tools
cp "$tooling"/tools/context_*.py "$tooling"/tools/consolidate_game_metadata.py tools/
export STALKER2_MODS_ROOT=/path/to/disposable/stalker2-mods
python3 tools/context_index.py build
python3 tools/context_index.py check
```

| Local input | Location and verification |
| --- | --- |
| Text index inputs | Supply `reference/cvars/cvar-cache.tsv` and `context/knowledge/taxonomy.json`. The cache uses tab-separated name, provenance marker, value, and help. Use the demo taxonomy as a schema example. |
| Authored records and reference text | Keep catalog JSON in `context/knowledge/` and restore cited source files at the paths recorded in the catalog. Optional documentation is discovered under `reference/ue4ss/`. Run `context_author.py check` for changed records and `context_index.py check` for the published index. |
| Mod source | `STALKER2_MODS_ROOT` is an absolute path to a separate checkout containing `projects/`. The demo uses the existing `projects/FSRControlPanel/` crawler root. The crawler also reads supported files under `profiles/graphics/` and `benchmarks/reports/`. |
| Structured metadata | Restore the corpus manifest under `reference/game-metadata/stalker2/manifest.json` and its declared original captures at the recorded paths. Run `context_index.py metadata-build` and `context_index.py metadata-check` to validate original bytes and the projection. The optional corpus consolidator describes its archive and capture-plan inputs via `--help`. |

`context_index.py build` creates the text database and source manifests under `context/`. Rebuild after relevant input changes. Keep archived inputs and generated files with the local workspace.

## Test

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

These are the same fixture-based commands used by the Python 3.12 CI workflow.

[MIT license](LICENSE)
