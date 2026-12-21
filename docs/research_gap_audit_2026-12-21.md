# THE_UNSEEN — scientific contribution / gap audit

**Audit date:** 2026-12-21  
**Status:** Preliminary focused audit; not a systematic review and not an external peer review  
**Repository baseline:** `main` at `86d929c5458a2bc75576fad00dd284970da18040`  
**Decision:** **No-go for Stage 2 feature expansion until a non-trivial limitation of the conventional baseline is demonstrated.**

## 1. Why this audit exists

External feedback asked the central question: what can THE_UNSEEN establish that a conventional injection–recovery and completeness analysis cannot?

This audit treats that as a falsifiable research question. It does not assume that a new framework is needed, and it does not treat software complexity, provenance fields, or a different vocabulary as a scientific contribution by themselves.

## 2. The current Stage 1 comparison is not yet a sufficient novelty argument

The Stage 1 protocol already gives the conventional arm:

- the same target light curves, preprocessing, time windows, quality flags and detector configuration as UERE;
- target-specific calibration injections, separated from held-out confirmatory injections;
- recovery estimates for each target and period/depth/duration cell, with binomial uncertainty;
- an explicit interpretation rule calibrated on development targets.

The UERE arm receives the same observations, detector outputs, and empirical recovery summaries, then applies a versioned profile and provenance-aware evidence-to-claim workflow.

This is a fair comparison design, but it exposes a scientific problem: if the conventional arm is allowed to use the same target-specific recovery evidence and an equally careful, predeclared interpretation rule, it may make the same scoped conclusions. A comparison against a deliberately weak or underspecified completeness threshold would not establish incremental scientific value.

The primary endpoint (unsupported scoped-absence conclusions on positive injections) is useful as a safety test, but it is not by itself evidence that UERE has unique scientific capability. A conventional workflow can also refuse to claim absence when the signal's recovery probability is low, uncertain, or outside the tested domain.

## 3. What the literature already covers

### 3.1 Kepler DR25 is more comprehensive than a generic completeness curve

Christiansen et al. (2020) measured detection efficiency by injecting signals into calibrated pixels and processing them through the pipeline. The work distinguishes pixel-level and flux-level injections, examines target properties and correlated noise, and describes how multiple-signal removal changes the effective observing window for later signals. The paper explicitly discusses limitations of each injection design: pixel-level injections provide broad target coverage but limited per-target signal mapping, while flux-level injections map signal dependence more deeply on fewer targets.

This is strong prior art for end-to-end injection–recovery, target variation, window effects and detector interactions. It makes a broad claim that conventional completeness ignores observational conditions untenable.

### 3.2 TESS target-specific sensitivity and window-function modelling already exist

Rodel et al. (2024), *TIaRA TESS 1*, uses real TESS SPOC light curves, per-target timestamps, window functions, measured noise and dilution, simulated transits, and sensitivity maps. It uses those maps to estimate yields and inform follow-up programs, including long-period and single-/two-transit cases. The paper explicitly computes observed phase coverage and event sampling from each target's timestamps.

That overlaps directly with several proposed THE_UNSEEN claims: connecting observation windows to signal detectability, producing target-specific sensitivity maps, and using sensitivity information to inform follow-up. These capabilities cannot be presented as novel merely because UERE represents them in a common evidence schema.

### 3.3 TESS pipelines already provide extensive search and validation context

The TESS Objects of Interest catalogue paper describes SPOC's per-sector light-curve processing, transit search, TCE generation, Data Validation diagnostics, and multisector searches. NASA's TESS data-handling documentation describes the SPOC processing and archive chain. Any claim about detecting or vetting candidates must be scoped against these established systems.

### 3.4 A very recent adjacent study needs full-text review

Guerra et al. (2026), *Explainable Screening of TESS Transit Candidates: Observational Confounding, Controlled Injections, and Independent BLS Evidence*, was listed as published 11 December 2026. Its title and abstract describe an interpretable screening model, observational confounding, controlled injections and independent BLS evidence on TESS targets. This is close enough to the project's current framing that its full methods, datasets and claims must be reviewed before any novelty statement. This audit has not yet completed that full-text review and makes no detailed claim about the paper's results.

## 4. Preliminary limitation assessment

| Candidate limitation | What the established methods already do | Preliminary assessment |
|---|---|---|
| Gaps and event-phase coverage | Window functions and timestamps are explicitly used in Kepler completeness products and TESS sensitivity workflows such as TIaRA. | **Not a defensible novelty claim.** |
| Target-to-target noise/sensitivity variation | Kepler DR25 uses broad pixel-level injections plus deeper flux-level injections; TESS studies use real target light curves and target-specific sensitivity. | **Not a defensible novelty claim.** |
| Multiple signals competing or being removed | Kepler DR25 discusses iterative multi-signal searches and changes to the effective window after signal removal. | **Not a defensible novelty claim without a much narrower demonstrated failure mode.** |
| Separating detection, vetting and geometric transit probability | Established completeness literature explicitly separates these quantities. | **Not novel.** |
| A non-detection is not proof of physical absence | This is a correct interpretation of conditional detection efficiency, not a limitation that requires a new framework. | **Not a new scientific result.** |
| Provenance, missing values and incompatible evidence are explicit | UERE's schema can make these easier to audit, but conventional analyses can record the same metadata and apply the same fail-closed rules. | **Potential software/reproducibility contribution; scientific increment not demonstrated.** |
| Choosing a follow-up observation | TESS follow-up and survey-yield work already use sensitivity information to inform follow-up; decision-theoretic scheduling is established more broadly. | **No novelty claim until compared with a strong domain-appropriate baseline.** |

## 5. The key scientific distinction that must not be blurred

Injection–recovery estimates a conditional quantity such as:

> Given that a transiting signal with specified parameters is present in this particular observed time series, how often does the declared search procedure recover it?

It does not, by itself, estimate:

> What is the probability that this star has a planet?

Nor does a low recovery fraction establish that no planet exists. Those are different inferential questions requiring additional population, geometric, astrophysical and measurement assumptions.

However, pointing out that distinction does not establish a new capability for UERE. A careful conventional completeness analysis can state the same conditional scope and refrain from making a physical-absence claim. UERE must show something beyond restating this correct interpretation.

## 6. Required next research work (before Stage 2)

### Gate A — complete the comparator review

1. Read the full TIaRA TESS 1 methods, results and caveats, including its treatment of window functions, target noise, dilution, cadence, single-transit and multi-sector cases.
2. Read the full Christiansen et al. (2020) DR25 injection/recovery paper and the relevant Kepler completeness product documentation.
3. Read the full Guerra et al. (2026) paper and identify overlap and differences in task, data, baseline, evaluation and claims.
4. Add other directly relevant TESS per-target injection/recovery and occurrence-rate methods; record search terms, dates, inclusion/exclusion decisions and exact claims.
5. For each proposed limitation, cite a concrete published method that fails to address it, not merely a paper that does not use UERE terminology.

### Gate B — formulate a falsifiable failure case

A candidate limitation is admissible only if all of the following are true:

- it occurs in a defined, reproducible TESS observational setting;
- the conventional method's assumptions or outputs cause a specific error, ambiguity or lost scientific decision;
- the issue cannot be resolved simply by providing the conventional analysis with the same provenance, per-target recovery estimates, uncertainty and scope information;
- the failure can be measured on data not used to develop the proposed remedy;
- the proposed remedy improves a scientifically meaningful endpoint under equal data, assumptions, detector, signal grid and compute/information budget.

If no such limitation survives, record that outcome. Do not manufacture a gap to justify the existing architecture.

### Gate C — test the strongest conventional baseline

The baseline must not be a straw man. It should include, as applicable:

- per-target and per-signal-cell injection–recovery estimates;
- uncertainty intervals and adequate injection counts;
- actual timestamps, gaps, quality masks and event-window coverage;
- local or time-dependent noise where the data support it;
- detector and vetting stages clearly separated;
- product, pipeline and configuration provenance;
- explicit unknown/unsupported states;
- a predeclared, scientifically conservative interpretation rule.

Only then can a comparison establish whether UERE adds value. If the conventional baseline can produce the same outputs with no meaningful loss, UERE's contribution should be described as an implementation, auditability or reproducibility tool—not a new astronomical reasoning method.

## 7. Current decision and implementation hold

**Do not implement the previous Stage 2 plan yet.** In particular, do not wire the per-cell calibration contract into the reasoning engine, add probabilistic confidence, or expand the TESS cohort solely to pursue the current novelty claim. Those steps would deepen the implementation before the research contribution is established.

The following existing work remains useful and should be preserved:

- the Stage 1 preregistered protocol and calibration-evidence contract;
- the reproducible TESS archive and injection workflows;
- the detector-comparison artifacts;
- UERE's provenance and explicit-unknown data model;
- the existing claim boundaries and scientific-readiness gates.

The Stage 1 protocol is a design document, not a confirmatory result. Its current comparison question should be treated as **under review**, not as a demonstrated contribution.

### Go/no-go rule

- **GO:** a specific, literature-supported limitation is identified; the strongest conventional baseline demonstrably fails on that case; and a pre-registered held-out experiment can test whether UERE remedies it.
- **PIVOT:** no scientific limitation is found, but users still benefit from an auditable, provenance-preserving reporting tool. Reframe the deliverable as research software / reproducibility infrastructure and evaluate usability, correctness and reproducibility—not superiority in astronomical inference.
- **STOP:** the proposed framework does not improve on a properly specified conventional workflow and no distinct software need is established.

No external reviewer has endorsed this audit. Independent astronomer review remains required before any scientific novelty or validation claim.

## 8. References

1. Christiansen, J. L. et al. (2020), “Measuring Transit Signal Recovery in the Kepler Pipeline. IV. Completeness of the DR25 Planet Candidate Catalog,” *The Astronomical Journal*, 160, 159. https://doi.org/10.3847/1538-3881/abab0b
2. Rodel, T. et al. (2024), “TIaRA TESS 1: estimating exoplanet yields from Years 1 and 3 SPOC light curves,” *Monthly Notices of the Royal Astronomical Society*, 529, 715–731. https://doi.org/10.1093/mnras/stae474
3. Guerrero, N. M. et al. (2021), “The TESS Objects of Interest Catalog from the TESS Prime Mission,” *The Astrophysical Journal Supplement Series*, 254, 39. https://doi.org/10.3847/1538-4365/abefe1
4. NASA TESS Science Support Center, “TESS Data Pipeline (SPOC).” https://heasarc.gsfc.nasa.gov/docs/tess/data-handling.html
5. Guerra, J. et al. (2026), “Explainable Screening of TESS Transit Candidates: Observational Confounding, Controlled Injections, and Independent BLS Evidence,” *Galaxies*, 14(6), 114. https://doi.org/10.3390/galaxies14060114 — identified from its published abstract; full-text screening is still outstanding.

## 9. Source notes

- The Stage 1 protocol is at `docs/stage1_preregistered_research_protocol.md`.
- The Stage 1 scoping synthesis is at `docs/stage1_scientific_framing_and_literature_review.md`.
- The TESS injection workflow and its limitations are at `docs/tess_injection_cohort.md`.
- This audit supplements those documents; it does not silently amend the frozen Stage 1 protocol or claim a new confirmatory study.


## 10. A concrete TESS-specific calibration question surfaced by the comparator review

The full TIaRA TESS 1 methods and limitations identify a narrower empirical question worth investigating, but it does **not** rescue the novelty claim for UERE.

TIaRA uses real TESS timestamps to model the observing window, measured light-curve noise and dilution. However, it does not run a full injection-and-recovery detector search for each simulated event. It estimates detection from an SNR model and applies an incomplete-gamma detection-probability function developed using Kepler results. In its limitations section, the authors explicitly note that Kepler and TESS observe different stellar populations and have different light-curve properties; they call for a TESS-specific study analogous to the Kepler DR25 work. They also linearly extrapolate detection efficiency for mono- and duotransit events and note that this extrapolation is not based on the same rigorous testing used for three-or-more-transit events.

This yields a concrete candidate research question:

> For a declared TESS light-curve product family and a fixed transit-search pipeline, how different are empirically measured TESS recovery probabilities for one-, two- and three-or-more-event signals from probabilities obtained by transferring a Kepler-calibrated detection function?

This could be a scientifically useful **TESS completeness-calibration study** if executed with a defensible detector, enough independently selected targets, target-level holdout, realistic injection epochs and durations, and uncertainty that accounts for clustering by target. It would need to compare empirical TESS injections directly with the Kepler-derived function, including mono-/duotransit strata, and report where the transferred function is calibrated or miscalibrated.

But this is not a capability that UERE uniquely provides. Conventional injection–recovery is precisely the established method capable of testing and correcting this transfer. A successful study would support a new empirical TESS sensitivity result or a reproducible calibration dataset, not a claim that an evidence-reasoning framework supersedes completeness analysis.

### Feasibility questions before adopting this pivot

1. Can the study execute a detector/search pipeline that is scientifically comparable to the pipeline whose efficiency is being claimed? Running BLS/TLS on public SPOC light curves is not equivalent to re-running the SPOC pixel-level pipeline.
2. Can the injection model preserve the product's cadence, quality masks, sector boundaries, gaps, dilution and time-dependent noise without silently changing the observational background?
3. Can one-event and two-event recovery be defined without reusing a multi-transit period-search criterion that is structurally incapable of finding those events?
4. Can a sufficiently large target-level sample and injection budget be assembled before the analysis is frozen?
5. Is the question already answered by a later TESS-specific empirical completeness study not yet captured in this focused review?

The project has now adopted this as the next empirical TESS study, retaining the long-period detectability/completeness-calibration direction. This is not a pivot to a different project and does not claim a new UERE method. The implementation and pilot protocol are documented in `docs/tess_tiara_transfer_calibration.md`; the current 11-target run is a feasibility pilot only.

### Source-specific notes

- TIaRA §2.4 describes the Kepler-derived incomplete-gamma detection-probability function.
- TIaRA §§5.6–5.8 discuss transit-shape approximations, transfer of Kepler detection efficiency to TESS, mono-/duotransit extrapolation and the limits of the selected SPOC FFI target sample.
- The authors specifically call for TESS-specific empirical work to improve detection-efficiency and false-positive characterization.

