# STALKER 2 modding profile

This optional profile shows how domain-specific retrieval can extend the engineering workflow. It adds CVar lookup and subsystem discovery, capture metadata, and source routes for known mod code. Supply your own local corpus and mod checkout.

`tools/context_stalker2.py` owns the profile's corpus defaults, selected Lua files, source discovery, command registration and objective routes. The metadata, code-reference, subsystem and research-route modules implement its domain operations. Engineering workspaces do not register these commands or discover these inputs. The consolidator shares the adapter's corpus destination and retains `--plan` with `--destination` for publishing a separate corpus.

Use a disposable copy of the knowledge corpus and its existing directory layout. Copy the StratumKB `tools/context_*.py` and `tools/consolidate_game_metadata.py` into that workspace's `tools/` directory. Then run:

```sh
export STRATUMKB_PROFILE=stalker2
export STALKER2_MODS_ROOT=/absolute/path/to/stalker2-mods
python3 tools/context_index.py build
python3 tools/context_index.py check
python3 tools/context_index.py subsystem nanite
```

The profile also recognizes an existing `STALKER2_MODS_ROOT` when `STRATUMKB_SOURCE_ROOT` and `STRATUMKB_PROFILE` are unset. Set `STRATUMKB_PROFILE=engineering` to select the general workflow explicitly.

| Input | Location and verification |
| --- | --- |
| Cache and catalog | Supply `reference/cvars/cvar-cache.tsv` and `context/knowledge/taxonomy.json`. The cache uses tab-separated name, origin marker, value, and help. Restore authored records and original references to the paths in the catalog. |
| Mod source and reference files | Use a separate mod checkout with `projects/`. The profile indexes its established FSRControlPanel, graphics profile, and benchmark roots, plus supported UE4SS reference text. Run `context_index.py check` to verify the indexed files. |
| Capture metadata | Restore `reference/game-metadata/stalker2/manifest.json` and its declared originals. Run `context_index.py metadata-build` and `context_index.py metadata-check`. The consolidator accepts local archives and capture plans described in its `--help`. |

For a new evaluation using the legacy layout, pass `--mods` to `context_snapshot.py freeze` instead of `--source`. The snapshot tool recognizes previously frozen STALKER 2 snapshots and trial manifests. Cache and capture results describe their input snapshots. Verify installed-build behavior separately.
