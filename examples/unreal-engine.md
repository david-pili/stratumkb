# Unreal Engine modding profile

This optional profile shows how domain-specific retrieval can extend the engineering workflow. It adds CVar lookup and subsystem discovery, capture metadata, and source routes for known mod code. Its fixed corpus and source defaults come from STALKER 2 and are not a general configuration for other Unreal projects. Supply your own local corpus and mod checkout.

`src/stratumkb/context_unreal_engine.py` owns the profile's corpus defaults, selected Lua files, source discovery, command registration and objective routes. The metadata, code-reference, subsystem and research-route modules implement its domain operations. Engineering workspaces do not register these commands or discover these inputs. The consolidator shares the adapter's corpus destination and retains `--plan` with `--destination` for publishing a separate corpus.

Install Stratum in an external virtualenv using the README instructions. Keep the knowledge corpus in its existing data layout, separate from both the installation and mod source checkout. Do not copy runtime tools into it. Then run:

```sh
export STRATUMKB_KNOWLEDGE_ROOT=/absolute/path/to/stalker2-knowledge
export STRATUMKB_PROFILE=unreal-engine
export UNREAL_ENGINE_MODS_ROOT=/absolute/path/to/stalker2-mods
stratum build
stratum check
stratum subsystem nanite
```

The profile is also selected by `UNREAL_ENGINE_MODS_ROOT` when `STRATUMKB_SOURCE_ROOT` and `STRATUMKB_PROFILE` are unset. Set `STRATUMKB_PROFILE=engineering` to select the general workflow explicitly.

When upgrading, replace `STRATUMKB_PROFILE=stalker2` and `STALKER2_MODS_ROOT` with the names above, update imports of `context_stalker2` to `context_unreal_engine`, and rebuild the text index. Old profile markers require a rebuild. The old settings are not aliases; a lone obsolete mod root reports a migration error. Corpus paths and historical capture identities are unchanged.

| Input | Location and verification |
| --- | --- |
| Cache and catalog | Supply `reference/cvars/cvar-cache.tsv` and `context/knowledge/taxonomy.json`. The cache uses tab-separated name, origin marker, value, and help. Restore authored records and original references to the paths in the catalog. |
| Mod source and reference files | Use a separate mod checkout with `projects/`. The profile indexes its established FSRControlPanel, graphics profile, and benchmark roots, plus supported UE4SS reference text. Run `context_index.py check` to verify the indexed files. |
| Capture metadata | Restore `reference/game-metadata/stalker2/manifest.json` and its declared originals. Run `context_index.py metadata-build` and `context_index.py metadata-check`. The consolidator accepts local archives and capture plans described in its `--help`. |

New snapshots require an explicit `--tool-wheel PATH`; full trial preparation installs that wheel in an external virtualenv. For a new evaluation using the legacy layout, pass `--mods` to `context_snapshot.py freeze` instead of `--source`. The snapshot tool recognizes previously frozen STALKER 2 snapshots and trial manifests. Cache and capture results describe their input snapshots. Verify installed-build behavior separately.
