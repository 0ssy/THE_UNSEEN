# Multi-target blind TESS injection-recovery cohort

## Purpose

The earlier TESS pilot used one target, one deterministic injection epoch per configuration, and a local period search around the injected period. Its 45 trials are useful as an initial injection-recovery smoke test, but they do not estimate a blind-search recovery rate across targets or random orbital phases.

This cohort workflow adds:
- manifest-driven preprocessing for multiple TESS SPOC target observations;
- explicit source and processed-file hashes;
- preservation of raw quality flags and excluded cadences;
- independent random injection epochs for each target/configuration;
- a blind BLS search over a fixed period range that does not receive the injected period;
- exact-period, harmonic-alias, and non-recovery outcomes;
- explicit window-function counts for expected and observed transit events;
- per-observation and pooled descriptive summaries.

It is an experimental evaluation harness. It does not itself select a scientifically representative target cohort or provide an independently validated astronomical completeness estimate.

## 1. Prepare a source manifest

Start from [the pilot manifest template](../data/manifests/tess_injection_cohort_pilot.example.json). It references the five local raw CSV products used in the existing TIC 25155310 pilot. The raw CSV files are intentionally not committed to GitHub.

Each observation entry contains:
- a unique `observation_id`;
- `target_id`, mission, instrument and time system;
- a human-readable `selection_rationale`;
- sector identifiers;
- one or more raw source CSV files;
- the exact column names for time, flux and quality.

For a multi-target evaluation, add separate observation entries for additional independently selected targets. Do not label a target as physically absent merely because no TCE is present. Record selection criteria and external catalogue references as provenance, not as detector inputs.

If multiple sectors belong to the same target and use the same time system, place them in one observation entry. The evaluator combines them while preserving sector gaps. It rejects duplicate or overlapping timestamps rather than silently dropping data.

## 2. Preprocess the cohort

```bash
python -m unseen.preprocess_tess_cohort \
  --manifest data/manifests/tess_injection_cohort_pilot.example.json \
  --output-dir data/processed/tess_cohort/pilot
```

The default accepted TESS SPOC quality value is exactly zero. Each source product is normalized independently using the median of its accepted cadences. All original columns and quality values are retained, with canonical `time`, `raw_flux`, `quality_flag`, `normalized_flux`, `relative_flux`, `usable_for_initial_analysis`, and `exclusion_reason` columns added.

The output is `processed_cohort_manifest.json`, which records the source-manifest hash, source and processed file hashes, source column mapping, quality rule, sector identifiers, row counts, normalization baseline, cadence and largest gap. It contains no detection or absence labels.

## 3. Run blind multi-epoch injection recovery

```bash
python -m unseen.evaluate_tess_injection_cohort \
  --manifest data/processed/tess_cohort/pilot/processed_cohort_manifest.json \
  --output data/processed/tess_cohort/pilot/injection_recovery_results.json \
  --periods-days 2 4 7 \
  --depths 0.001 0.003 0.005 \
  --injection-durations-hours 2 \
  --epochs-per-configuration 5 \
  --min-period-days 1 \
  --max-period-days 10 \
  --seed 20261220
```

For every observation, period, depth and duration combination, the evaluator draws independent epochs uniformly over one injected period from the first observed time. It injects a multiplicative box-shaped dimming into usable cadences. The injection has no limb darkening, ingress/egress, or instrument-specific transit response.

The BLS search is blind to the injected period, depth and epoch. It searches the same configured period interval and duration grid for every trial, then refines around its best coarse-grid period. Only after the search is complete does the evaluator compare the recovered period with the injected period.

The default exact-recovery criterion is a relative period error no greater than 1%. Harmonic aliases (half, double, one-third, triple, two-thirds and three-halves period) are reported separately. Other outcomes are recorded as non-recovery.

## 4. Window-function and quality metrics

For each injection, the result records:
- expected transit centres within the observed time baseline;
- transit centres with at least one usable in-transit cadence;
- the fraction of expected transit centres observed;
- total in-transit cadences and usable in-transit cadences;
- the in-transit quality-retention fraction.

The observed-transit fraction is an event-centre coverage diagnostic. The quality-retention fraction describes how many sampled in-transit cadences survive the quality filter. Neither is automatically equivalent to UERE's general event-window coverage or the fraction of the full observation window observed.

Trials with fewer than two observed injected transits are reported as `insufficient_observed_transits` and excluded from the period-recovery denominator. Trials with too few usable cadences are reported separately.

## 5. Baseline and scoring interpretation

The original, uninjected light curve is searched once with the same blind BLS configuration for each observation. Its best period and BLS power are recorded as a baseline. It is not assumed to be a negative control: a real astrophysical signal may already be present in the original light curve.

BLS power and its change after injection are descriptive search statistics. They are not calibrated false-alarm probabilities. The runner does not calculate a false-alarm rate, validate a planet, or infer true absence.

The pooled recovery rate is conditional on the supplied cohort, quality filter, time span, search interval, duration grid, injection distribution and BLS implementation. It is not a universal TESS completeness estimate. Do not compare missions or instruments as though they were interchangeable; any cross-mission comparison requires compatible target selection, product types, units, time systems, search scope and injection assumptions.

## 6. Current pilot status and next acceptance gate

The included manifest template contains **one target** (TIC 25155310) across five sectors. It is a pipeline smoke test only. It is not a multi-target result and must not be presented as evidence of cross-target generalization.

A scientifically interpretable cohort requires multiple independently selected targets, a documented target-selection plan, product-level provenance, and a prespecified analysis configuration. The cohort should include varied noise and observation-window conditions rather than selecting only high-quality light curves. External catalog labels, if used, must remain separate from the blind search inputs and be scoped to what the catalog actually confirms.

No raw TESS data are committed by this workflow. Keep raw and processed files in the ignored data directories and commit only manifests, code, documentation and approved aggregate results.
