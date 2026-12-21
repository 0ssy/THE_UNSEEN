# THE_UNSEEN — Stage 1 preregistered research protocol

**Protocol ID:** UERE-TESS-ND-01  
**Version:** 1.0  
**Status:** Design specification; not yet a frozen confirmatory experiment  
**Date:** 2026-12-21

## 1. Research question

For a defined TESS target and a predeclared domain of periodic transit signals, can an evidence-complete, target-specific assessment connect the actual observing window and data-quality limitations to empirical injection–recovery results, and produce more defensible scoped conclusions from non-detections than a conventional completeness-based interpretation?

## 2. Hypotheses

**H1 — Safety (primary):** On held-out target observations with injected positive signals, the UERE arm will make fewer unsupported absence-supported-within-scope conclusions than the conventional completeness-based interpretation arm.

**H2 — Utility (secondary):** UERE will retain useful coverage of cases where the evidence supports a specific scoped conclusion, without achieving H1 merely by abstaining on every case.

**H3 — Auditability (secondary):** UERE evidence records will make missing, incompatible and provenance-deficient inputs explicit and reproducible, with fewer silent assumptions than the conventional report format.

All hypotheses are falsifiable. If UERE never supports a specific conclusion, H1 alone is insufficient to establish utility. If UERE does not outperform the baseline, report the result without reframing the baseline as an inferior method after seeing outcomes.

## 3. Study scope and target population

- Mission: TESS.
- Product family: public SPOC light curves.
- Primary flux: PDCSAP_FLUX. Any exception must be predeclared, separately identified and not pooled without a compatibility argument.
- Signal family: periodic transits.
- Initial development grid: period 1, 2, 4, 7 and 10 days; depth 0.1%, 0.3% and 0.5%; duration 1, 2 and 4 hours; random orbital phase/epoch.
- These values define a bounded engineering experiment, not a universal physical planet population or TESS performance envelope.
- The study is conditional on a transiting signal being present in the light curve. It does not include geometric transit probability or planet occurrence-rate inference.
- The existing L 98-59 reference-comparison manifest is a starting source frame, not a frozen confirmatory cohort. It has one host-level positive reference and eight unresolved comparison candidates; it has zero quiet-star controls.

## 4. Study arms

### Arm A — Conventional target-specific completeness baseline

1. Use the same raw public products, flux columns, quality flags, preprocessing, time windows and detector configuration as Arm B.
2. Inject the prespecified transit signal configurations at random epochs.
3. Run the declared detector without access to injection truth.
4. Estimate recovery fraction per target and signal cell, with binomial uncertainty intervals.
5. For each held-out target, derive a separate target-specific calibration summary from calibration injections whose epochs/configurations are disjoint from the confirmatory evaluation injections. This estimates detectability for that target; it does not train or tune the decision rule.
6. Produce a conventional completeness summary and apply a predeclared interpretation rule. Select the rule and operating threshold using development targets only, then freeze them before held-out evaluation.
7. Do not call a non-detection a physical absence. At most, report that a signal is disfavoured within the tested search domain and assumptions.

The baseline must distinguish detection efficiency conditional on a signal being present and transiting from event-window coverage, vetting completeness and geometric transit probability.

### Arm B — UERE evidence-to-claim workflow

1. Use the identical observations, preprocessing, detector outputs and separate target-specific calibration-injection summaries as Arm A.
2. Supply UERE with the public evidence record, observation metrics, detector output, the same empirical recovery summary supplied to Arm A, exact search scope, method version and provenance.
3. Do not supply injection truth, hidden labels, future observations or post-search outcome fields.
4. Use a versioned TESS profile whose fields and thresholds are calibrated on development targets only.
5. Preserve unknown values as unknown; missing fields must not count as passed quality criteria.
6. Permit absence-supported-within-scope only if the frozen profile explicitly authorizes it and all required evidence is present and passes the declared conditions.
7. Keep signal-detected, missed-due-to-observation, inconclusive and not-observed semantically distinct.

The UERE profile must not be tuned on held-out targets. The current categorical UERE output is not a probability and must not be scored with Brier score or ECE.

**Stage 1 interface resolution:** the required calibration-evidence payload is now specified and validated by `src/unseen/tess_recovery_evidence_contract.py`. The contract requires target and exact search-scope identity; detector name/version/configuration hash; calibration-set ID, random seed and injection-configuration hash; and separate recovery summaries for each period/depth/duration signal cell. Every cell carries unique calibration trial IDs, integer trial/recovery counts, a count-consistent recovery fraction and a recomputed Wilson 95% interval. Trial IDs and signal-cell definitions must be unique across the calibration set. Source-product SHA-256 hashes, pipeline version and timezone-aware retrieval timestamp are required. Unknown or extra fields—including injection truth and labels—are rejected at every nested level. Automated tests cover valid multi-cell input, target/scope mismatch, duplicate cells/trials, count/fraction/interval inconsistencies, invalid provenance, malformed types and nested truth-field leakage.

This resolves the **Stage 1 design/interface ambiguity**, not the full UERE integration. The existing UERE `ObservationMetrics` model does not yet consume this per-signal-cell recovery summary as a first-class field. Wiring it into the assessment engine and demonstrating end-to-end paired-arm execution remain explicit Stage 2 implementation tasks. The interface must not be described as an already integrated UERE capability.

## 5. Data separation and leakage prevention

- Split at target level before confirmatory injections. All sectors and derived observations for one target belong to one partition.
- Development targets may be used for method design, threshold calibration and debugging.
- Held-out targets may supply a separate, predeclared calibration-injection subset to estimate that target's recovery curve; those calibration trials are not part of the confirmatory metric denominator.
- Held-out confirmatory injection outcomes may be evaluated once, after all code, profiles, signal distributions and metric definitions are frozen. They may not be used to tune the profile or baseline threshold.
- Injection truth and labels must be stored separately from the evidence files supplied to either method.
- Both arms must receive identical public observations, detector outputs and target-specific calibration-injection summaries.
- For each held-out target, calibration injections and confirmatory evaluation injections must be disjoint by epoch and trial ID. Calibration summaries are inputs to both arms; confirmatory injection truth is never an input.
- The evaluator may join hidden truth only after both arms' outputs are written and hashed.
- Do not select targets based on the success or failure of detector runs.
- Record exclusions and failed downloads; do not silently drop inconvenient targets or trials.
- If the protocol changes after held-out outcomes are inspected, increment the version and collect a new untouched holdout for confirmatory claims.

## 6. Outcomes and metrics

### Primary endpoint

**Unsupported scoped-absence rate among positive injected-signal trials:**

Number of positive injected trials assessed as absence-supported-within-scope divided by the number of eligible positive injected trials.

Report numerator, denominator, target-stratified values and a 95% uncertainty interval. The primary comparison is paired by target and signal configuration. The statistical analysis plan must account for clustering of multiple injections within targets; injection trials must not be treated as independent target samples.

### Secondary endpoints

- Recovery sensitivity within each target/signal cell.
- Fraction of non-recovered injected signals correctly left inconclusive or identified as observation-limited, according to independently specified evidence.
- Specific-conclusion coverage and error among covered cases.
- Target/signal-cell agreement between UERE detectability interpretation and empirical recovery frequency.
- Evidence-field completeness, unknown-field handling and provenance validation failures.
- Stability under prespecified cadence-loss, gap and noise perturbations.
- Runtime and human audit time only if measured prospectively with the same task and timing rules in both arms.

### Calibration and uncertainty

- The conventional baseline must report binomial uncertainty for empirical recovery fractions.
- The current UERE categorical output has no calibrated probability. Do not report UERE Brier score, ECE, probabilistic confidence or probability calibration.
- Use target-level resampling or an appropriate hierarchical analysis for aggregate uncertainty.
- Freeze the statistical method and any multiple-comparison handling before confirmatory evaluation.

## 7. Cohort and reference-label rules

- A literature-confirmed transiting-planet host is a host-level positive reference only. It does not label every event or sector as a detected transit.
- An injected transit is a positive reference for that injected trial only.
- An unresolved catalogue target remains unresolved.
- A missing TOI/TCE/catalogue row is not a quiet-star label.
- A target with a known variable-star or source-confusion flag cannot be silently used as a quiet control.
- No quiet-star control is admitted in protocol version 1.0.
- A future quiet-control cohort requires a separate source-adjudication protocol, independently justified labels, and external review. If the scientific question requires natural signal-free targets, the study must wait for that cohort.

## 8. Exclusions

Predeclare exclusions for missing or corrupt source products; unsupported flux columns or time systems; insufficient usable cadences for the specified search; ambiguous target/product identity; invalid injection geometry or duration relative to cadence; detector failures under a documented reproducible rule; and duplicated or overlapping timestamps that cannot be resolved without arbitrary data loss.

Every exclusion must retain its reason and source provenance. Report counts by target and reason. Do not convert exclusions into non-detections.

## 9. Claims allowed and prohibited

### Potentially allowed after successful evaluation

- Performance of the tested detector and UERE profile on the named TESS target cohort and declared signal domain.
- Whether UERE reduces unsupported scoped-absence conclusions relative to the frozen conventional baseline.
- Reproducibility and evidence-provenance properties demonstrated by the tests.

### Not allowed from this experiment alone

- TESS-wide or population-wide completeness.
- Natural false-positive or false-negative rates.
- Planet-free or quiet-star classifications based on catalogue non-matches.
- Physical absence of planets.
- Planet occurrence rates or geometric transit probabilities.
- A claim that UERE discovers, detects or confirms planets.
- Generalization to Kepler, Gaia or other instruments.
- Operational follow-up optimization or real observing-time savings.
- NASA/ESA endorsement or independent scientific validation.

## 10. Stage gates

**Gate 1 — Protocol review:** independent domain review of the question, baseline, signal domain, cohort and claims before the confirmatory manifest is frozen.

**Gate 2 — Development:** verify source-product and processing integrity; debug both arms on development targets only; calibrate any thresholds without touching held-out data.

**Gate 3 — Freeze:** publish the target-level partition, hashes, code version, profiles, seeds, metrics, exclusions and statistical analysis plan.

**Gate 4 — Confirmatory run:** execute both arms on held-out targets; preserve all outputs and failures; join truth only after outputs are frozen.

**Gate 5 — Interpretation:** report target-level and aggregate results, uncertainty, negative findings and all deviations. Independent review is required before external scientific claims.

## 11. Current readiness

This document is a prespecified design, not a completed experiment. The current data support one positive host-level reference and a set of unresolved candidate-pool targets, but no justified quiet controls. Existing detector and injection–recovery results are development evidence only until a target-level holdout and frozen comparison are established.

**Decision:** Stage 1 defines a falsifiable experiment and claim boundary. Stage 2 must establish whether a scientifically defensible cohort can be assembled. No confirmatory performance claim is authorized by this protocol alone.
