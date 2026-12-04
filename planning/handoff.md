# Implementation handoff

## Direct evidence source expansion

Implemented `show evidence:ID --sources [--budget BYTES]` and `--source N`.
CLI and callable policy gates precede original access; stale record/taxonomy
checks protect selectors. `context_knowledge.SourceCheck` retains one bounded
verified buffer per path, shared by hashing, anchor resolution and display.
Current drift and historical pin mismatch withhold text without repinning.
`context_passages.py` provides conservative Lua function boundaries independent
of domain adapters; uncertain or other anchors use labeled context windows.
Output includes source numbers, pin/boundary status, byte-bounded previews and
continuation guidance. Ordinary show matches pre-change HEAD byte for byte.

Validation uses a fresh wheel installation under `/tmp/stratum-expansion-venv`.
The refined wheel is now installed in the operational
`~/.local/share/stratum/venv`; all installed production Python bytes match this
checkout. Resolved Lua boundaries are distinct from displayed completeness,
clipped results offer a copyable focused show command, and show help documents
the 1-based reference index and UTF-8 byte budget. Both regression suites pass,
and installed real-case acceptance matches all 22 original lines at 104–125:
all-sources output is 5,997 bytes, source 4 is 1,945 bytes after the output refinement. All authored pins,
originals and STALKER index hashes were preserved. The tooling reference and
self-index were regenerated and checked after the coherent batch. See
[detailed validation](validation.md#direct-evidence-source-expansion) for test
counts, baseline identities, reproduction and allocation experiments.

This completes the scoped direct-expansion increment. Lua boundary recognition
is not full syntax validation; long passages can require focused selection or
numbered read. No helper traversal, additional language parsers, automatic claim
grading, M2, runtime behavior or productivity measurement is claimed. Those
remain separate authorization boundaries; no user-dependent check remains for
this increment.

## Structured CVar reference construction

Added `stratum author ref --cvar NAME` with optional `--unpinned`. The Unreal Engine adapter resolves an exact case-sensitive cache name, selects a unique printable original field, and strictly verifies the file digest before returning the existing reference shape. CLI dispatch requires the Unreal Engine profile and both references/CVar feature switches. Missing or duplicate names, ambiguous fields and source drift fail explicitly. The original PATH ANCHOR form remains supported. See [validation](validation.md#structured-cvar-reference-construction).

All 75 tool/package tests and 17 consolidation tests passed from a fresh candidate wheel installation. The tested wheel was subsequently installed into the operational `~/.local/share/stratum/venv`, including schema retrieval from the previous increment. Its installed command resolves the reported TSR CVar to the original cache at line 5899. Source artifacts and historical research records were preserved. M2 remains the next planned milestone requiring separate authorization.

## Authoring schema retrieval

Added `stratum author schema TYPE` for capability, evidence, experiment, finding, question and taxonomy. `context_author.schema` returns a standalone Draft 2020-12 schema with the selected definition and shared helpers. The canonical schema lives in `src/stratumkb/resources/knowledge.schema.json` and ships in wheel/source packages. Schema retrieval uses the templates policy gate and requires no index. Source/evidence validation remains in the existing authoring and catalog checks. See [validation](validation.md#authoring-schema-retrieval).

Validated from a fresh external wheel installation with 71 tool/package tests and 17 consolidation tests. The operational installation retained the previously installed release at that point; the later CVar increment above installs both changes. The original candidate distributions were temporary under `/tmp/stratum-schema-dist`. This increment leaves M2 as the next planned milestone requiring separate authorization.

## External virtualenv installation

Complete: StratumKB 0.1.0 is an installable, dependency-free Python package with the `stratum` CLI and equivalent `python -m stratumkb` entry point. Runtime code lives in `src/stratumkb/`; `tools/` contains development regressions. The operational installation is `~/.local/share/stratum/venv`, outside all project and knowledge checkouts. Local wheels/source distributions live in ignored `dist/`. No PyPI release was published.

Workspace operations require `--knowledge-root PATH` or an absolute `STRATUMKB_KNOWLEDGE_ROOT`; CLI selection wins. Current-directory and script-relative root inference are removed. Existing profile/source selection remains supported. Output, knowledge, and source roots reject installation overlap, and knowledge context symlinks cannot escape their root. Index/author operations take explicit roots; the consolidator keeps capture-plan state on a per-operation instance. Package resources supply synthetic demo data without copying runtime tools into generated projects.

Schema-2 snapshots capture explicit wheel bytes/version/hash outside project data. Full preparation creates a fresh permanent external virtualenv and installs the chosen captured/candidate wheel offline. Candidate knowledge patches and feature policies remain separate. Failed preparation cleans its owned environment. Verification checks the wheel and workspace inventories without requiring the disposable environment. Schema-1 verification/preparation retain historical captured-tools behavior. Source-only trials create neither a toolchain nor an environment/index. See [evaluation](../docs/evaluation.md).

The STALKER knowledge checkout now owns project data, research, and project-specific regressions/evaluations only. Its vendored production modules and duplicated upstream tests were removed after installed-package coverage passed. Both STALKER instruction files use the external executable, explicit knowledge root, `unreal-engine`, and `UNREAL_ENGINE_MODS_ROOT`. Corpus originals, capture identities, archived evaluation outputs, and STALKER evidence pins are unchanged; corpus hardening remains paused.

## Validation

Passed 70 installed-package/tool tests and 17 consolidation tests on Python 3.15.2, plus 29 STALKER-specific regressions. Wheel and source distributions install in clean external virtualenvs; source installation and trial preparation were exercised offline. Coverage includes unavailable development sources, unwritable installed package files, no project-local runtime dependency, root precedence/containment/isolation, candidate wheel selection, failure cleanup, policy arms, historical snapshots, and source-only trials. CI now builds distributions and runs these checks with Python 3.12; remote CI was not run in this session. Existing SQLite ResourceWarnings remain non-failing.

The STALKER ordinary index retains 501 source inputs; metadata verification retains 780,082 records and logical projection hash `9c2efac728a534f69f1b5adeb1ff368db16ac991f57502c628400f9bb17cedfd`. Installed retrieval smoke checks cover exact CVars, Nanite exploration, curated goals/history/context, metadata search and metadata-to-Lua routes. No game runtime or agent-productivity measurement was performed. [Detailed evidence and reproduction](validation.md#external-virtualenv-installation).

The self-KB indexes package sources and the generated tooling reference. Its feature-ablation finding was reviewed against current policy-arm/history checks; citations were regenerated through `stratum author ref`, retaining the original mechanism’s historical provenance. Regenerate/check the reference and build/check once after coherent source changes, as described in [self-knowledge](../docs/self-knowledge.md).

## Final freeze review

Implementation is frozen. Twenty focused checks passed for all five evaluation writers’ existing-output and required-argument safeguards. Final distributions, installed package provenance/bytes, and reviewed sources match; no implementation changes were made during review. The safeguards provide preflight existence checks, not atomic concurrent publication. Previous suite results were reused; unaffected suites and the full corpus check were not repeated. See [freeze review](validation.md#final-freeze-review). Both ordinary indexes and the separate tooling reference are fresh after the documentation record is published.

## Reusable knowledge from the installation work

Added three source-backed findings: [installed-package independence](../context/knowledge/installed-package-independence.json), [trial runtime lifecycle](../context/knowledge/trial-runtime-lifecycle.json), and [publication guard boundaries](../context/knowledge/publication-guard-boundaries.json). Each has a separate static evidence record with generated source pins and explicit applicability limits. These preserve acceptance-test design, wheel/environment identity boundaries, and the distinction between preflight guards and atomic publication; routine setup details and test counts remain in documentation. The existing feature-ablation finding is retained.

Retrieve with `goal 'installed package isolation'`, `goal 'snapshot wheel virtualenv lifetime'`, or `history 'evaluation output overwrite'`. All six added records and 14 source references passed local authoring validation before one coherent build/check batch. This is knowledge authoring with static source/test evidence, not a new runtime experiment; production implementation and distribution artifacts remain frozen.

## Next authorized boundary

This installation/migration task does not start generic retrieval expansion, M2 judgments, artifact generalization, or published release infrastructure. When separately requested, resume the smallest applicable [implementation milestone](implementation.md). Historical milestone evidence remains in the validation record and Git history. Develop Stratum with an external editable virtualenv; use normal wheel/source installation for project work. Keep project-specific research out of the distribution.

## Catalog query freshness wording

Changed shared `COVERAGE` in `src/stratumkb/context_knowledge.py` and the freshness paragraph in `docs/retrieval.md`. Separate-process disposable acceptance covers successful check followed by all shared-notice query paths, a miss, minimum packet byte accounting, selected citation drift and unrelated input drift. See [validation](validation.md#catalog-query-freshness-wording). This wording-only increment adds no persistent state, reads or flags.
