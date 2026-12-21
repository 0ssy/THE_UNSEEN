# Stage 1 — Scientific framing and literature review

**Protocol version:** 1.0  
**Status:** Stage 1 working synthesis; not a systematic review and not evidence of novelty.  
**Prepared:** 2026-12-21

## Executive decision

THE UNSEEN must not claim novelty for the general ideas that astronomical non-detections depend on observing conditions, that survey catalogues are incomplete, that selection effects matter, or that injection–recovery can estimate detection efficiency. These are established parts of transit-survey methodology.

The most defensible research direction to test is narrower:

> **For a defined TESS target and a predeclared domain of periodic transit signals, can an evidence-complete, target-specific assessment connect the actual observing window and data-quality limitations to empirical injection–recovery results, and produce more defensible scoped conclusions from non-detections than a conventional completeness-based interpretation?**

This is a research hypothesis, not a demonstrated capability. Stage 1 defines how it will be tested. No claim of scientific improvement is made until the comparative experiment succeeds on held-out observations and survives independent review.

## 1. Specific astrophysical question

A transit search returns a result for a particular light curve, detector, search configuration and period/depth/duration domain. A non-detection does not have a domain-free interpretation. The scientific question is whether the observations and analysis were capable of recovering a specified class of transiting signals.

The first TESS study will focus on **target-specific detectability and interpretation of non-recovered injected transit signals**, not on estimating the occurrence rate of planets, proving that targets are planet-free, or producing a new transit detector.

### Scope of the first study

- **Mission/instrument:** TESS, public SPOC light-curve products.
- **Primary data product:** PDCSAP_FLUX, with exact product identity, cadence, quality flags, time system and provenance recorded.
- **Search family:** periodic transit-like signals.
- **Initial method-development domain:** periods 1–10 days; injected depths 0.1%, 0.3% and 0.5%; durations 1, 2 and 4 hours; random orbital phase/epoch.
- These are proposed experimental design values, not universal TESS sensitivity limits. They must be checked against target properties, cadence and the selected sample before the evaluation manifest is frozen.
- **Primary unit of inference:** one target–observation–search-domain record. Multiple sectors for a target must retain their gaps and sector provenance.
- **Out of scope:** occurrence rates, planet-radius completeness unless stellar parameters and dilution are adequately supported, physical absence of planets, population-wide TESS completeness, false-positive rates, and mission-independent performance claims.

The signal grid is a starting design. If archive availability, cadence or target properties make part of it invalid, the protocol must be amended and versioned before the confirmatory run—not silently adjusted after inspecting held-out outcomes.

## 2. What the literature already establishes

### 2.1 Detection efficiency and injection–recovery are established

Kepler DR25 measured pipeline detection efficiency by injecting simulated transit signals into calibrated pixel data and processing those data through the pipeline. The resulting efficiency depended on signal strength, orbital period and target properties. This is a mature precedent, not a novel feature of THE_UNSEEN. [1]

Kepler completeness models distinguish detection completeness from vetting completeness, and incorporate window functions and geometric transit probability when estimating population sensitivity. [2, 3] These distinctions matter: recovery by a search algorithm, successful vetting, and the probability that a planet transits are different quantities.

TESS studies also perform target- or sample-specific injection–recovery analyses to estimate detection sensitivity as a function of period and transit depth or planet radius. Published examples include the nearby mid-to-late M-dwarf occurrence study and young-star completeness work. [4, 5] A TESS injection–recovery pipeline, by itself, is therefore not a novel contribution.

### 2.2 TESS candidate catalogues have explicit vetting and reliability limits

The TESS Objects of Interest catalogue paper describes the stages between threshold-crossing events, triage, human vetting and follow-up. It discusses incompleteness and cases where TESS photometry alone cannot resolve source confusion. [6] Work on TESS false alarms further documents the importance of systematic effects, stellar variability and reliability characterization. [7]

The TESS Follow-up Observing Program coordinates follow-up observations to establish stellar parameters, confirm candidates, refine radii and measure masses; it also aims to reduce duplicated observations. [8] THE_UNSEEN must not present a generic next-observation heuristic as a replacement for this established community process.

### 2.3 Target selection and sample definition are part of the scientific model

TESS target selection is not a random census of all stars. The TIC/CTL target-priority work describes how stellar radius, expected photometric precision and expected sector coverage affect target prioritization. [9] Population-level completeness must therefore account for the sample actually searched, the target-selection function, the detection process and (where relevant) geometric transit probability.

A target list assembled from available archive products is not automatically representative. The current L 98-59-centered matched-parameter frame is purposive and cannot support population-level inference.

### 2.4 Evidence provenance and explicit limits are useful, but not automatically novel

THE_UNSEEN already separates observation-quality evidence, detector output, search scope and provenance in its UERE records. This can support auditable interpretation. However, a common schema or explicit uncertainty vocabulary is not, on its own, a scientific result. The project must demonstrate a measurable improvement over a clearly specified conventional workflow.

## 3. Provisional contribution hypothesis

The proposed contribution is **not** a new transit detector and **not** a replacement for injection–recovery completeness estimation.

The testable contribution hypothesis is:

> When the same TESS observations and search outputs are interpreted under the same predeclared signal domain, a provenance-preserving evidence-to-claim workflow can reduce unsupported scoped-absence conclusions while retaining useful, correctly scoped conclusions, compared with a conventional completeness-threshold interpretation.

This hypothesis has two parts:

1. **Evidence completeness:** UERE makes explicit which required observation, detector, scope and provenance fields are measured, missing or incompatible, instead of silently treating missing values as acceptable.
2. **Decision quality:** on held-out target observations, its scoped conclusions and abstentions are at least as safe as a conventional target-specific completeness baseline, with a measurable advantage on a predeclared primary endpoint.

The first part is a software property that can be tested. The second is the scientific claim and must be demonstrated empirically. If the second part is not supported, the paper must report that result and narrow the contribution to an auditable evidence representation.

## 4. Comparison with existing approaches

| Existing approach | Established capability | What THE_UNSEEN must demonstrate beyond it |
|---|---|---|
| Target-specific injection–recovery | Empirical recovery efficiency over an injected signal domain | Better interpretation of the resulting non-detections, not merely more injections |
| Completeness maps / detection-efficiency models | Estimate detection probability as a function of signal and target properties | Correctly preserve the domain and assumptions when making a scoped statement |
| Window-function analysis | Quantifies whether expected events fall in observed time coverage | Show that combining event coverage with other evidence changes decisions usefully |
| Pipeline vetting and candidate triage | Assess false alarms and astrophysical false positives | Do not duplicate or claim to replace these processes |
| TESS follow-up coordination | Coordinates complementary observations and limits duplication | Demonstrate an independently validated information-value improvement before claiming follow-up optimization |
| UERE evidence records | Separate observations, detector outputs, unknowns, scope and provenance | Prove better reproducibility or decision quality against a specified baseline |

## 4.1 Directly relevant TESS search and vetting systems

The closest existing TESS systems must be treated as substantive comparators, not background citations:

- **SPOC / TESS Science Processing Operations Center:** the mission pipeline produces calibrated light curves, threshold-crossing events and Data Validation products. UERE is not a replacement for this detection and validation chain.
- **MIT Quick-Look Pipeline (QLP):** searches multi-sector full-frame-image light curves and delivers candidate/vetting reports. Its current public documentation also records photometry and quality-flag changes; product version and sector provenance therefore belong in any reproducible evidence record.
- **TESS Exoplanet Vetter (TEV):** the TESS Science Office describes this as the source of truth for TOIs and the TOI promotion process; it ingests SPOC and QLP candidates and now hosts a TCE catalogue. Catalogue membership and dispositions are time-varying and must be snapshotted with retrieval date/version.
- **LEO-Vetter (Kunimoto et al. 2025):** a fully automated flux- and pixel-level vetting framework explicitly designed to support TESS occurrence-rate studies. This is a particularly close comparator for candidate vetting and false-positive discrimination. THE_UNSEEN must not claim novel vetting capability without a direct task-level comparison against LEO-Vetter or a clear explanation of why the research question is outside its scope.
- **Injection–recovery completeness workflows:** established Kepler DR25 and TESS occurrence-rate analyses already estimate detection efficiency across injected signal parameters. UERE's possible contribution is limited to the downstream evidence-to-claim interpretation and provenance/unknown handling, which remains a hypothesis to test.

These systems are not interchangeable. The study must compare only on overlapping tasks and available inputs; no claim is made that every system exposes an identical API or can be executed on every selected target.

## 4.2 Literature search and screening record

This Stage 1 map is a focused scoping review, not a PRISMA-style systematic review. To make the initial search reproducible, the following search families were used on 2026-12-21:

| Search family | Search terms / source | Inclusion rule | Resulting role in protocol |
|---|---|---|---|
| Kepler completeness | “Kepler DR25 injection recovery completeness”; NASA ADS / journal DOI records | Peer-reviewed pipeline injection or completeness methodology | Establishes injection–recovery and reliability as prior art |
| TESS completeness | “TESS injection recovery completeness transit occurrence”; NASA ADS / journal DOI records | Peer-reviewed TESS target/sample sensitivity study | Establishes mission-specific completeness precedents |
| TESS pipeline products | SPOC pipeline, Data Validation, MAST TESS data-product documentation | Official mission/archive technical documentation | Defines available products and detector outputs |
| TESS alternative search | “TESS Quick-Look Pipeline QLP”; MIT TESS Science Office | Official pipeline documentation and methods paper | Establishes FFI search and multi-sector context |
| TESS vetting/catalogues | “TESS Exoplanet Vetter TEV TCE catalogue”; “TESS Objects of Interest catalog” | Official catalogue documentation and peer-reviewed catalogue paper | Establishes candidate triage, vetting and catalogue limitations |
| Automated vetting | “LEO-Vetter TESS flux pixel level vetting occurrence rates” | Peer-reviewed current TESS vetting system | Defines a close adjacent comparator and novelty boundary |
| Follow-up | TESS Follow-up Observing Program (TFOP) | Official mission follow-up documentation | Prevents unsupported follow-up optimization claims |

**Screening decisions:** prioritize peer-reviewed papers, official mission pipeline documentation and archive specifications; exclude generic astronomy QA systems unless they share the target-specific non-detection interpretation task. The key included sources and their relevance are listed below. Search coverage is not exhaustive: a full systematic search, duplicate removal, abstract/full-text screening log and formal novelty review remain pre-publication tasks.

### Direct comparator interpretation

- **Primary quantitative comparator:** conventional target-specific injection–recovery completeness analysis using identical observations, preprocessing, signal domain and detector outputs.
- **Mission pipeline context:** SPOC produces the calibrated short-cadence light curves, threshold-crossing events and Data Validation products used in the selected product family.
- **Alternative TESS search context:** QLP independently processes full-frame images, performs multi-aperture photometry and searches multi-sector light curves. QLP and SPOC products are not interchangeable; any cross-pipeline comparison requires explicit cadence, flux, quality-flag and preprocessing compatibility.
- **Catalogue/vetting context:** TEV is the TESS Science Office interface for TOI/TCE curation and promotion; its catalogues are living resources and must be snapshotted by retrieval date.
- **Adjacent automated vetting:** LEO-Vetter performs flux- and pixel-level candidate vetting and is designed to support occurrence-rate studies. Its task is candidate vetting, not the same as UERE's proposed evidence-to-claim assessment of a specified non-detection. It is nevertheless a necessary adjacent comparator for any broad claim about TESS vetting, false positives or candidate assessment. Its published results make clear that the project cannot claim to have invented TESS completeness/reliability analysis.

## 5. Evaluation design required to test the contribution

### 5.1 Conventional baseline

The baseline must be a conventional, target-specific injection–recovery completeness workflow using the same light curves, preprocessing, signal domain and detector configuration as the UERE evaluation. It must estimate recovery frequency (with uncertainty) in each target/signal cell. Any rule that turns a completeness estimate into a scoped conclusion must be declared before confirmatory evaluation and calibrated only on development data.

The baseline must distinguish:
- detection efficiency conditional on a signal being present and transiting;
- event-window coverage;
- vetting or astrophysical validation, which this first study does not establish;
- geometric transit probability, which is not part of pipeline recovery conditional on a transiting injection.

### 5.2 UERE arm

The UERE arm receives only the public evidence available at decision time: target and product provenance, observation metrics, declared search scope, detector result and a frozen TESS profile. It must not receive injection truth, hidden labels, or post-search outcome fields. The profile and all decision thresholds must be frozen before the held-out run.

UERE currently emits categorical assessments, not calibrated probabilities. Brier score, ECE or probability-calibration claims are therefore not valid for the current categorical output. If probabilistic outputs are introduced later, that is a separately versioned method requiring its own calibration protocol.

### 5.3 Held-out evaluation

Split at the **target level**, not by individual injection trial. No target, sector-derived observation or near-duplicate light curve from a held-out target may leak into development or threshold selection. Freeze:
- target selection criteria and rationale;
- target and product identifiers;
- product URIs and hashes;
- sector/cadence and flux-column rules;
- preprocessing and quality filters;
- injection distributions, random seeds and search configurations;
- detector and UERE versions;
- baseline and UERE thresholds;
- metric definitions and exclusions.

Injection truth is retained separately and joined only after both arms have generated their outputs.

### 5.4 Primary and secondary metrics

The primary endpoint should be the rate of **unsupported scoped-absence conclusions** among held-out injected-signal trials where the injection truth establishes that a signal was present. Report numerator, denominator and an uncertainty interval. A positive injected signal is ground truth for that trial only; it does not imply the unmodified target light curve is signal-free.

Secondary endpoints:
- sensitivity to injected signals within the declared signal domain;
- specificity of the distinction between detected, observation-limited and inconclusive outcomes, where the relevant reference labels exist;
- abstention rate and selective error among non-abstained cases;
- evidence-field completeness and provenance audit failures;
- agreement between predicted detectability and empirical recovery by target/signal cell;
- robustness of conclusions under predeclared cadence-loss, gap and noise perturbations;
- computation cost and human audit time, if measured using a prospective and reproducible protocol.

Report target-level results and uncertainty; do not rely only on pooled injection counts. Repeated injections into the same target are not independent target samples.

### 5.5 What this design cannot establish without additional evidence

The current cohort contains one literature-confirmed transiting-planet host and eight unresolved matched-parameter candidates. None of the eight candidates is a justified quiet-star control. Catalogue non-matches and absence of a TCE/TOI entry cannot be converted into negative labels.

Consequently, the first injection-based comparison can evaluate **conditional recovery of artificial signals in real backgrounds** and whether the method avoids overclaiming for those trials. It cannot estimate natural false-positive rates, prove the unmodified light curves contain no transits, measure population completeness, or validate physical absence. A separate independently justified control cohort and additional reference data are required for those claims.

## 6. Stage 1 acceptance criteria

- [x] The scientific question is explicit, narrow and testable.
- [x] The literature map identifies the closest established methods and prevents unsupported novelty claims.
- [x] The contribution hypothesis is stated as a falsifiable comparison, not an asserted result.
- [x] The conventional baseline and UERE information boundaries are specified.
- [x] The target-level holdout and leakage controls are specified.
- [x] Primary and secondary metrics, limitations and claim boundaries are documented.
- [x] The machine-readable protocol and recovery-evidence contract pass automated consistency tests.
- [ ] The project owner and an independent astronomer complete a documented design review before confirmatory cohort selection.

**Stage 1 internal deliverables:** research question, falsifiable hypotheses, focused literature/comparator map, reproducible initial search strategy, conventional baseline, UERE information boundaries, target-level holdout/leakage rules, endpoints, exclusions, claim limits, machine-readable protocol and automated integrity tests are implemented. The independent design-review sign-off remains an external gate; it must not be represented as complete merely because an invitation was sent. No confirmatory cohort may be frozen until this review is documented.

## Comparator matrix and novelty boundary

| System / method | Established role | Required treatment in this study |
|---|---|---|
| SPOC | Mission pipeline, TCE production and Data Validation | Use as the primary public product/detection context; do not claim to replace it |
| QLP | Independent TESS FFI photometry and multi-sector transit search | Record as an alternative pipeline context; do not pool QLP and SPOC products without a compatibility plan |
| TEV / TCE catalogue | TESS Science Office TOI/TCE curation and dispositions | Use as dated reference metadata, not as a complete negative-label source |
| LEO-Vetter | Automated flux- and pixel-level candidate vetting for occurrence-rate studies | Compare scope and outputs explicitly; avoid duplicate novelty claims |
| Conventional injection–recovery | Target/signal-specific empirical recovery efficiency | Primary quantitative baseline |
| UERE | Proposed evidence-to-claim layer | Must demonstrate incremental safety or auditability beyond the above |

## References

1. Christiansen, J. L. et al. (2020), “Measuring Transit Signal Recovery in the Kepler Pipeline. IV. Completeness of the DR25 Planet Candidate Catalog,” *AJ*, 160, 159. https://doi.org/10.3847/1538-3881/abab0b
2. Bryson, S. et al. (2020), “A Probabilistic Approach to Kepler Completeness and Reliability for Exoplanet Occurrence Rates,” *AJ*. https://doi.org/10.3847/1538-3881/ab8a30
3. “A Unified Treatment of Kepler Occurrence to Trace Planet Evolution. I. Methodology” (2023), *AJ*. https://doi.org/10.3847/1538-3881/acebc8
4. “The Occurrence Rate of Terrestrial Planets Orbiting Nearby Mid-to-late M Dwarfs from TESS Sectors 1–42” (2023), *AJ*. https://doi.org/10.3847/1538-3881/acd175
5. “Using Photometrically Derived Properties of Young Stars to Refine TESS’s Transiting Young Planet Survey Completeness” (2023), *AJ*. https://doi.org/10.3847/1538-3881/acf4f0
6. Guerrero, N. M. et al. (2021), “The TESS Objects of Interest Catalog from the TESS Prime Mission,” *ApJS*, 254, 39. https://doi.org/10.3847/1538-4365/abefe1
7. “False Alarms Revealed in a Planet Search of TESS Light Curves” (2023), *RNAAS*. https://doi.org/10.3847/2515-5172/acb149
8. NASA TESS Follow-up Observing Program, overview and working-group charter. https://tess.mit.edu/followup/
9. Stassun, K. G. et al. (2019), “The Revised TESS Input Catalog and Candidate Target List,” *AJ*, 158, 138. https://doi.org/10.3847/1538-3881/ab3467
10. Kunimoto, M. et al. (2025), “LEO-Vetter: Fully Automated Flux- and Pixel-level Vetting of TESS Planet Candidates to Support Occurrence Rates,” *AJ*, 170, 280. https://doi.org/10.3847/1538-3881/ae070a
11. Huang, C. X. et al. (2020), “Photometry of 10 Million Stars from the First Two Years of TESS Full Frame Images: Combining Machine Learning and Aperture Photometry,” *Research Notes of the AAS*, 4, 206. https://doi.org/10.3847/2515-5172/abca2e
12. MIT TESS Science Office, “Quick-Look Pipeline (QLP)” documentation and data-release notes. https://tess.mit.edu/qlp/
13. TESS Science Office, “TESS Exoplanet Vetter (TEV) Website” and TOI/TCE catalogue documentation. https://tess.mit.edu/toi-releases/tess-exoplanet-vetter-tev-website/
14. Twicken, J. D. et al. (2018), “The TESS Science Processing Operations Center,” *Proceedings of SPIE*, 10704, 107040C. https://doi.org/10.1117/12.2312898

**Review note:** This is a focused, reproducible starting map, not an exhaustive systematic review. LEO-Vetter, QLP and TEV are now explicitly included as close TESS comparators. A systematic search strategy, screening log, complete version-specific implementation comparison and astronomer review are still required before manuscript claims or cohort freeze.
