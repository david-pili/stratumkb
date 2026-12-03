# Artifacts

Engineering artifacts are preserved inputs to extraction and research. This contract separates existing UE4SS archive consolidation and consumption from the planned generation workflow. Artifact creation, collection, extraction, authored knowledge and retrieval have different responsibilities.

## Existing collection and consolidation

`src/stratumkb/consolidate_game_metadata.py` inventories local tar.gz archives, validates members without using archive extraction APIs, hashes bytes, classifies known outputs, stages originals and archives, writes a provenance manifest, verifies it and publishes without replacing an existing destination. Commands are `inventory`, `build`, `verify`; `--plan PATH --destination PATH` selects a separate capture corpus. Use `--help` before restoring inputs; invoking legacy defaults assumes archives at the explicitly selected knowledge root, not the shell directory.

Legacy defaults are `start.tar.gz`, `ingame.tar.gz`, `modded.tar.gz` and `reference/game-metadata/stalker2/`. There are no such archives in this distribution. Known categories include Lua types, C++ headers, UHT headers, SDKs, reflection JMAP, USMAP, object/actor dumps and logs. Unknown files are preserved under capture originals. Classifying/preserving an artifact does not mean a structured extractor supports it.

The manifest records source archive/member, capture, size, timestamp, SHA-256, category and destination; archives are also preserved and hashed. Equal generated type/header content shares a destination. Distinct bytes for the same relative name remain capture variants; SDKs and observations remain capture-specific. Selection prefers clean captures and does not imply that generated defaults are factory defaults. Unsafe paths, duplicate members, conflicting destinations, missing associations, changed sources and unmanaged extra files in managed trees are rejected.

Publication uses Linux `renameat2` with no-replace behavior (or Windows rename); unsupported platforms fail rather than silently replacing a corpus. Equivalent existing corpora verify successfully; differing corpora refuse overwrite. Preserve older corpora and publish new captures to a separate destination. Original source archives remain necessary for default verification; an existing manifest alone does not prove availability.

## Capture plans and provenance

The existing capture-plan format is a consolidation interface, not the future generator recipe schema. Schema version 1 requires `build_identity`, `identity_evidence`, `captures` and matching executable identity declarations. Each capture supplies `id`, workspace-relative `archive`, `condition` (`clean`, `modded`, `unknown` in that order), `notes`, and `executable_sha256`. A known executable digest must be 64 lowercase hex characters; each capture must match it. Unknown identity uses null at both levels and permits only one isolated capture. Output is a version 2 corpus manifest. Destination must be inside the knowledge workspace and separate from the legacy corpus, including ancestors/descendants.

Legacy manifests contain historical STALKER 2-specific attribution and some fixed identification assertions. Treat these as recorded provenance with explicit independent-verification limits. A Steam manifest, user-reported executable hash, generated engine version, and capture association are distinct evidence. None proves current installed-build compatibility. Do not reuse legacy labels as verified facts for new captures.

## Structured extraction

`src/stratumkb/context_metadata.py` consumes selected reflection JMAP definitions and UObject text observations. It currently requires all three legacy JMAP capture associations under `builds/unverified-captures/captures/`; missing object dumps are explicit coverage gaps. New consolidation plans and alternative destinations do **not** automatically become queryable metadata. This is a current integration gap, not a generic adapter interface.

Extraction streams large containers, preserves property variants and exact source locators (JSON pointers or byte/line spans), hashes canonical projection records, and separates definition and instance lanes. Qualified definition identity differs from capture-scoped instance addresses. Capture-local address membership is not a dependency or call edge. Type/header/SDK preservation does not imply parsing, compilation or runtime correctness.

Publication, locking and verification are specified in [architecture](architecture.md#construction-and-publication). Use [metadata retrieval](retrieval.md#optional-unreal-engine-operations) to distinguish projected detail from deep original resolution. Corpora are initial Unreal/UE4SS examples, not mandatory directory structures for every engineering domain.

## Maintenance and availability

Before relying on an artifact, confirm the original archive, manifest, selected originals, required runtime and generator prerequisites are locally available. Diagnose separately whether absence blocks extraction, deep verification or new generation. Synthetic tests can validate algorithms without proving private-corpus availability.

After intentional source changes, reconsolidate into a new verified destination; do not edit manifests/hashes to make checks pass. Run metadata build/check only when the extractor supports that destination and identity. Text build/check is separate. No automatic regeneration scheduler, incremental extraction, cross-build reconciliation or generation garbage collector exists. Preserve old metadata generations when historical records depend on them; retention policy remains undesigned.

## Planned generation direction

After the generic foundation is validated, use one concrete engineering resource to establish a small generation workflow. Requirements for each domain-specific recipe are:

- Identify generator executable/version or script revision, prerequisites, required permissions and platform/runtime conditions.
- Declare authoritative inputs, versions and hashes, expected outputs, capture identity and working conditions. Keep unknowns explicit.
- Distinguish automated execution, manual steps and runtime-dependent captures. Record actual execution conditions and outcome, including failures and partial outputs.
- Validate output existence, format, integrity and task-specific completeness before publication. A successful process exit alone is insufficient.
- Preserve originals and provenance; keep variants and separate captures/builds. Publish non-destructively and make source locators resolvable.
- Define regeneration triggers: changed input or generator identity, build/runtime change, invalid output or a newly required coverage condition. Record why regeneration was required.
- Feed validated artifacts to an appropriate extractor; keep generated metadata separate from authored behavioral findings and expose both through existing retrieval where justified.

These are lifecycle requirements, not a committed recipe schema, process runner or orchestration architecture. Begin with the smallest representative resource and inspectable commands; do not generalize an execution framework before a second concrete requirement. Future UE4SS generation may need manual runtime interaction and controlled capture conditions; it is not authorized or implemented by documenting this direction. [Milestone M3](../planning/implementation.md#m3--one-artifact-generation-workflow) defines the entry gate.
