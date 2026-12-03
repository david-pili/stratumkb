# StratumKB — paired research report card

**Date:** 2026-12-03 | **Objective:** STALKER 2 Lumen reflection quality and hardware ray tracing | **Assessment:** Promising, preliminary.

## Observations

| Metric                      | Stratum   | Conventional | Reduction |
|-----------------------------|----------:|-------------:|----------:|
| Total tokens                | 220,076   | 610,855      | 64.0%     |
| Input tokens                | 218,144   | 607,966      | 64.1%     |
| Cached input                | 163,840   | 521,088      | 68.6%     |
| Uncached input              | 54,304    | 86,878       | 37.5%     |
| Output tokens               | 1,932     | 2,889        | 33.1%     |
| Reasoning tokens            | 37        | 209          | 82.3%     |
| Recorded token-usage events | 6         | 11           | 45.5%     |
| Raw rollout file size       | 464.6 KiB | 690.0 KiB    | 32.7%     |

- Voluntary, objective-dependent use of structured retrieval, subsystem discovery, exact CVar lookup and existing research.
- More targeted implementation guidance and reuse of existing code; substantially equivalent core technical conclusion with fewer tokens and inference cycles.
- Both approaches preserved runtime uncertainty; neither validated hardware RT in-game.

## Shortcomings

- **Exploratory breadth:** Conventional research additionally identified post-process properties, Zone Kit material edits, Ray Reconstruction distinctions and more external mod evidence. Stratum may encourage premature convergence; recurrence is untested.
- **Experimental controls:** Different working directories, goal-mode instructions, clarification requirements and catalog-write restrictions. Only one run per condition; elapsed time may include user wait time.
- **Cost attribution:** Token totals include cached input; 64% fewer tokens does not imply 64% lower monetary cost. Savings cannot be attributed exclusively to Stratum.
- **Coverage:** Knowledge authoring, cumulative learning benefits and generalization across objectives remain unmeasured.

## Verdict / next step

Retain the architecture and current agent guidance. Repeat matched, read-only trials with identical prompts, workspace, model settings and goal mode; measure token usage, elapsed time, evidence quality and discovery breadth. Treat this as a naturalistic paired evaluation, not a controlled benchmark.

# Prompt
Research task — Environmental audio

Investigate how refelection quality in stalker 2 can be improved, see if hardware raytracing is an option, lumen may be a good starting point

Determine:

    What mechanisms are potentially available to a mod developer.

    Whether previous research or existing mods have established a viable approach.

    What evidence supports the proposed approach and what remains unverified.

Produce a concise research report with references to the supporting evidence.

This is a research-only task. Do not implement a mod, modify project files, update the knowledge catalog or perform runtime experiments.

# Response
## Stratum Enabled
Improving visual reflections through Lumen tuning is a credible modding route. Hardware ray tracing remains an unverified option for STALKER 2. I interpreted “reflection quality” as visual reflections because you mentioned Lumen; acoustic reflections would require a separate investigation.

The potentially available mechanisms are:

| Mechanism | Expected benefit and limits |
|---|---|
| Increase reflection tracing resolution | r.Lumen.Reflections.DownsampleFactor controls tracing resolution. Reducing downsampling is a strong candidate for sharper reflections, with increased GPU cost. |
| Tune reconstruction and temporal filtering | Reconstruction samples and temporal accumulation offer noise/stability tradeoffs. More accumulation can reduce flicker but slow response; permissive temporal clamping can increase ghosting. |
| Expand roughness coverage | r.Lumen.Reflections.MaxRoughnessToTrace determines which surfaces receive dedicated reflection rays. Increasing it may improve rough-surface reflections at additional cost. |
| Tune screen traces and Lumen scene coverage | Potentially improves visible detail and distant content. Disabling screen traces can expose missing geometry or approximation errors rather than improve quality. |
| Hardware Lumen with hit lighting | Offers triangle-based tracing and higher-quality reflection lighting, provided the shipped renderer supports it. |

The first three mechanisms are described directly in the preserved CVar cache. These are historical controls and help text, with target-build availability and effective behavior still unverified. Epic explains the screen-trace fallback and scene-representation limitations in its Lumen technical documentation.

Existing work provides useful precedents:

- Local LumenLive research already supplies a tuning interface and restoration design. Its checks used offline mocks; live writes, visual improvements and GPU costs remain unvalidated. The research handoff explicitly records those limits. The underlying FSRControlPanel source demonstrates console dispatch with readback.
- Ultra Plus documents reflection-quality controls, reflection-distance tuning and denoising options. This establishes an existing mod approach, although its author’s claims do not independently establish improvements on your build. Mod description
- Real Tracing Settings describes software tracing as the default/recommended route and labels its hardware option as intended for a future engine update. Its description therefore does not establish working hardware RT. Author’s changelog

Hardware RT needs a separate feasibility gate. The cache records r.RayTracing=0 alongside enabled Lumen hardware toggles; those values cannot prove an active hardware path. Epic requires project-level hardware RT support, compatible hardware/RHI, and a restart when changing project support. Hit lighting adds further rendering cost. A toggle alone does not establish that the shipped build contains the necessary support. Epic requirements

My recommendation is to investigate reflection resolution and filtering first. A later validation task should identify the exact game build, compare fixed scenes and frame times, verify accepted settings, and restore original values. Hardware RT would additionally require evidence that hardware tracing actually executes.

stratum check passed for 500 source hashes. No files were changed and no runtime experiments were performed.

## Conventional Agent
Visual reflection quality has a credible modding path through Lumen tuning. Hardware ray tracing is an engine capability, but the evidence reviewed does not establish a working hardware-RT mod for S.T.A.L.K.E.R. 2. Research checked 3 December 2026.

A mod developer has three practical avenues:

| Mechanism | Potential improvement | Evidence and limits |
|---|---|---|
| Engine.ini or UE4SS CVar controls | Increase reflection tracing resolution; adjust filtering, temporal accumulation, screen traces, and roughness coverage. | The preserved game CVar snapshot contains these controls. It describes downsampling as a main performance control. Presence does not establish writability or effective rendering changes. |
| Post-process settings | Raise reflection quality, scene detail, lighting quality, and tracing distance to reduce noise or missing reflected objects. | Epic documents these controls and their GPU costs; the captured game types expose corresponding fields. Epic’s Lumen settings |
| Asset/material changes through Zone Kit | Correct surface roughness or material behavior on particular reflective objects. | GSC documents material and material-instance replacement. Rebuilding distance fields or changing renderer support requires further investigation. Zone Kit guide |

Existing work provides useful precedents:

- Ultra+ is the strongest current lead. Its documentation describes BetterReflectionSDFs, denoising options, and reflection-distance adjustments. Its November 2026 changelog reports improved surface-cache coverage and removal of a reflection tweak causing screen-trace mismatch. This establishes an actively maintained approach based on software Lumen and lighting controls; the improvements remain author-reported here. Ultra+ description, changelog
- LJ’s Crystal Clear Reflections publishes Temporal=0 and DownsampleFactor=0. Its claims of switching to SSR and having no performance cost are not established by those settings: neither explicitly selects SSR, and disabling temporal filtering does not guarantee less noise. Treat it as a comparison candidate, not a verified prescription. Mod description
- The local Lumen Live panel provides a CVar-control implementation precedent. Its documented tests use mocks; they establish neither in-game visual gains nor hardware-RT activation. Validation limits

Hardware RT remains conditional. Epic requires project-level hardware-RT support, a compatible rendering backend/GPU, and the appropriate lighting mode. It can improve reflected geometry and support hit lighting, with substantial scene-update costs. The local snapshot records r.RayTracing=0 while Lumen hardware switches are 1; those subordinate switches therefore cannot prove activation. This also does not prove hardware RT was compiled out. Epic’s requirements

Ray Reconstruction claims are separate evidence: NVIDIA defines it as denoising/reconstruction, so its availability does not demonstrate hardware triangle tracing. NVIDIA documentation

Recommended direction: investigate a focused software-Lumen quality profile, using Ultra+ as prior art. Higher tracing resolution, suitable filtering, and improved scene coverage have stronger support than a hardware-RT toggle. Remaining unknowns are current-build setting acceptance, visible benefit during motion and off-screen reflection, GPU/memory cost, and actual hardware-RT readiness. Resolving those would require a separately authorized validation phase.

No project files were changed and no runtime experiments were performed.
