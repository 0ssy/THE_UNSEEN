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

## Reference-diversity multi-target pilot

The original `tess_cohort_targets_pilot.example.json` remains a one-target pipeline smoke test. A second, explicitly purposive manifest is now provided at [`tess_cohort_reference_diversity_pilot.example.json`](../data/manifests/tess_cohort_reference_diversity_pilot.example.json). It includes five target contexts:

- TIC 25155310: the existing project pilot, with no external disposition assigned.
- TIC 307210830 (L 98-59): a confirmed transiting-planet host; the selected sectors are from the published TESS discovery observations.
- TIC 150428135 (TOI-700): a system with four confirmed planets in the NASA Exoplanet Archive.
- TIC 24265684: a target with one upstream TCE statistics CSV record; no independent planet confirmation is asserted.
- TIC 346418409 (TOI 1423.01): a published false-positive case whose TESS event was traced to nearby eclipsing binary TIC 346418402.

The last case is a source-confusion example, **not** a signal-free or physically absent target. Likewise, a confirmed planet host is not a positive label for every event in its light curve, and a TCE-only record is not a confirmed planet. All reference statuses and source URLs are carried as target-selection provenance and are not passed to the blind BLS search.

The sample is deliberately small and purposive. It is not a representative TESS cohort, a balanced classifier dataset, a non-detection benchmark, or a calibrated completeness estimate. It exists to exercise retrieval and injection-recovery across varied real light curves and reference contexts. Known astrophysical signals are not masked before injection, so they can compete with or alias injected signals; the original-light-curve BLS result is a baseline, not a signal-free negative control.

Run the reference-diversity pilot with:

```bash
python -m unseen.fetch_tess_cohort \
  --target-manifest data/manifests/tess_cohort_reference_diversity_pilot.example.json \
  --output-dir data/raw/tess_cohort/reference_diversity_pilot \
  --max-products-per-target 2 --exptime-seconds 120

python -m unseen.preprocess_tess_cohort \
  --manifest data/raw/tess_cohort/reference_diversity_pilot/raw_cohort_manifest.json \
  --output-dir data/processed/tess_cohort/reference_diversity_pilot

python -m unseen.evaluate_tess_injection_cohort \
  --manifest data/processed/tess_cohort/reference_diversity_pilot/processed_cohort_manifest.json \
  --output data/processed/tess_cohort/reference_diversity_pilot/injection_recovery_results.json \
  --periods-days 2 4 7 --depths 0.001 0.003 0.005 \
  --injection-durations-hours 2 --epochs-per-configuration 2 \
  --min-period-days 1 --max-period-days 10 --seed 20261220
```

The workflow runs the reference-diversity pilot with the same retrieval, preprocessing and blind injection configuration. It requires at least three targets to yield public products, preserves unavailable/download-error states, and uploads the raw and processed manifests, processed light curves, and aggregate results. Raw FITS and raw light-curve CSV downloads are not uploaded. Before preprocessing, the fetcher reads flux directly from the named FITS table column, preferring `PDCSAP_FLUX` and recording its unit and time-reference metadata; it does not use the generic Lightkurve `.flux` property for the analysis values. The real-cohort workflow requires `PDCSAP_FLUX` on every selected product, so SAP-only or unsupported products block the run rather than being silently mixed into the cohort. The workflow is manually dispatched from GitHub Actions (Actions → TESS reference-diversity multi-target pilot → Run workflow) to avoid repeated live archive downloads on code pushes.

## Completed reference-diversity pilot run (2026-12-13)

The live MAST workflow completed successfully: [GitHub Actions run 49081930220](https://github.com/0ssy/THE_UNSEEN/actions/runs/49081930220). It retrieved all five requested targets, nine public 120-second SPOC products, and no unavailable targets or download errors. All nine products were read directly from their FITS PDCSAP_FLUX column; the recorded flux unit is e-/s and the FITS time reference is BTJD/TDB with BJDREF 2457000. The workflow artifact (ID 16662458543) contains the raw and processed manifests, nine processed light-curve CSVs, the 90-trial results, and the run summary; it is retained for 30 days. A durable metadata/results summary is checked in at [tess_reference_diversity_pilot_2026-12-13.json](../results/real_data/tess_reference_diversity_pilot_2026-12-13.json).

| Target | Sectors | Largest gap (days) | Mean observed-transit fraction | Exact recovery | Harmonic aliases | Not recovered |
|---|---:|---:|---:|---:|---:|---:|
| TIC 25155310 | 1, 2 | 1.44 | 0.892 | 0/18 | 0/18 | 18/18 |
| TIC 307210830 (L 98-59) | 2, 5 | 56.46 | 0.444 | 8/18 | 4/18 | 6/18 |
| TIC 150428135 (TOI-700) | 1, 3 | 28.86 | 0.526 | 11/18 | 5/18 | 2/18 |
| TIC 24265684 | 1 | 1.13 | 0.972 | 18/18 | 0/18 | 0/18 |
| TIC 346418409 (TOI 1423.01) | 16, 56 | 1061.93 | 0.039 | 1/18 | 5/18 | 12/18 |

Across all 90 eligible trials, exact period recovery was 38/90 (42.2%), harmonic aliases were 14/90 (15.6%), and 38/90 (42.2%) were not recovered. Alias types were 11 half-period and 3 double-period cases. The observed-transit fraction is a per-injection event-window sampling fraction, not a global completeness or sensitivity estimate.

Two diagnostic patterns matter:

- TIC 25155310 had high injected-event sampling (mean 0.892), but the blind search repeatedly returned its pre-existing 3.2887-day baseline BLS signal instead of the injected 2-, 4-, or 7-day periods. This is a competing-signal failure mode, not evidence that the target lacks a signal.
- TIC 346418409 had a 1061.93-day gap between its two selected sectors and a mean observed-transit fraction of only 0.039; its exact recovery was 1/18. The low recovery coincides with poor event-window coverage, illustrating why a non-detection cannot be interpreted without observation context. This pilot does not establish causality or a calibrated gap-response curve.

TIC 24265684 achieved 18/18 exact recoveries in its single-sector product, but this is only one target and one short observing baseline. The confirmed-host and false-positive reference statuses were retained as provenance and were not passed to the blind BLS search. The false-positive target is a source-confusion example, not a signal-free negative control.

This remains a small purposive engineering pilot: two epochs per period-depth configuration, no signal-free negative control, no masking of known natural astrophysical signals, and no mission-wide completeness claim. The 42.2% figure must not be presented as TESS-wide performance.

## 1. Select targets and retrieve public products

Start from [the editable target-list example](../data/manifests/tess_cohort_targets_pilot.example.json). It contains the existing TIC 25155310 pilot target only, so it is a pipeline smoke test rather than a scientific cohort. Add further independently selected targets and a documented selection rationale for each.

Retrieve public 120-second TESS SPOC products:

```bash
python -m unseen.fetch_tess_cohort \
  --target-manifest data/manifests/tess_cohort_targets_pilot.example.json \
  --output-dir data/raw/tess_cohort/pilot \
  --sector-ids 1 2 3 4 5 \
  --max-products-per-target 10
```

The downloader filters MAST search results to public products, the requested exposure time and optional sectors. It downloads with `quality_bitmask="none"` so the original quality flags remain available, saves the exact product filename/data URI and file hashes, and writes `raw_cohort_manifest.json`. Use a new, empty output directory for every retrieval; the fetcher refuses to overwrite an existing run. The analysis CSV is constructed directly from the FITS TIME, PDCSAP_FLUX (preferred; SAP_FLUX is recorded as a fallback), PDCSAP_FLUX_ERR/SAP_FLUX_ERR when present, and QUALITY columns. The generic Lightkurve .flux property is not used for the analysis values. FITS BJDREFI/BJDREFF, TIMEUNIT, TIMESYS, selected flux field and column unit are retained in provenance.

Targets with no matching public products are listed under `unavailable_targets`; this is archive availability, not evidence of no TCE or no astronomical signal. Search/download errors are recorded separately. Both states are carried into the processed manifest rather than silently dropping those targets. The injection evaluator requires at least one successfully processed observation and will not turn an unavailable target into a negative example. The downloader does not choose targets or assign astronomical labels.

If the raw CSV products already exist, you can instead start from [the raw-source manifest example](../data/manifests/tess_injection_cohort_pilot.example.json), which references the five local files from the existing pilot. Raw FITS and CSV files are intentionally not committed to GitHub.

Each source-manifest observation entry contains:
- a unique `observation_id`;
- `target_id`, mission, instrument and time system;
- a human-readable `selection_rationale`;
- sector identifiers;
- one or more raw source CSV files;
- the exact column names for time, flux and quality.

For a multi-target evaluation, add separate observation entries for additional independently selected targets. Do not label a target as physically absent merely because no TCE is present. Record selection criteria and external catalogue references as provenance, not as detector inputs.

If multiple sectors belong to the same target and use the same mission, instrument and time system, place them in one observation entry. The evaluator combines them while preserving sector gaps. It rejects duplicate target/instrument/time-system groups, reused processed files and duplicate or overlapping timestamps rather than silently double-weighting or dropping data.

## 2. Preprocess the cohort

For a freshly downloaded cohort, preprocess the generated raw manifest:

```bash
python -m unseen.preprocess_tess_cohort \
  --manifest data/raw/tess_cohort/pilot/raw_cohort_manifest.json \
  --output-dir data/processed/tess_cohort/pilot
```

For already-downloaded pilot CSVs, pass `data/manifests/tess_injection_cohort_pilot.example.json` as the input manifest instead.

The default accepted TESS SPOC quality value is exactly zero. Each source product is normalized independently using the median of its accepted cadences. All original columns and quality values are retained, with canonical `time`, `raw_flux`, `quality_flag`, `normalized_flux`, `relative_flux`, `usable_for_initial_analysis`, and `exclusion_reason` columns added. As in the existing TESS preprocessing pipeline, normalized values are populated only for accepted cadences; excluded rows remain NaN. Only per-product median normalization is applied: this cohort preprocessor does not detrend stellar variability or instrumental systematics, perform outlier clipping, interpolate gaps, or run pixel/centroid vetting. Flux-error validity is reported separately and is not used as an additional exclusion rule.

The output is `processed_cohort_manifest.json`, which records the raw-cohort manifest hash, original target-list hash, retrieval start/completion timestamps, fetcher and preprocessing software versions, MAST query defaults, source and processed file hashes, source column mapping, quality rule, sector identifiers, row counts, normalization baseline, cadence and largest gap. Use a new, empty output directory for each preprocessing run; previous provenance artifacts are not overwritten. It contains no detection or absence labels.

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

The default exact-period-match criterion is a relative period error no greater than 1%. Harmonic aliases (half, double, one-third, triple, two-thirds and three-halves period) are reported separately. Other outcomes are recorded as non-recovery. Each trial is also compared with a blind BLS search on the original, uninjected light curve: an incremental exact-period recovery requires that the baseline did not already match the injected period and that the injected search's BLS power increased. Baseline matches are not credited as injection-attributable recoveries, and trials without a valid baseline BLS result are excluded from the incremental-recovery denominator. Recovered epoch phase, depth error and duration error are reported as continuous secondary diagnostics; they do not change the primary period-match label.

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

The incremental recovery rate is a period-match diagnostic relative to the original light curve with a positive BLS-power change, not a calibrated detection probability. BLS power and its change after injection are descriptive search statistics. They are not calibrated false-alarm probabilities. The runner does not calculate a false-alarm rate, validate a planet, or infer true absence.

Use a new result filename for each run; the CLI refuses to overwrite an existing result file.

The evaluation output carries forward the source-manifest hash, target-list hash, retrieval timestamps, fetcher/preprocessor/evaluator software versions, MAST query defaults, target-selection metadata, unavailable targets and download errors so the evaluated sample can be audited against the requested cohort. Its `target_count` is the number of targets with processed observations; `requested_target_count` also includes targets recorded as unavailable or failed during retrieval.

The pooled recovery rate is conditional on the supplied cohort, quality filter, time span, search interval, duration grid, injection distribution and BLS implementation. It is not a universal TESS completeness estimate. Do not compare missions or instruments as though they were interchangeable; any cross-mission comparison requires compatible target selection, product types, units, time systems, search scope and injection assumptions.

## 6. Current pilot status and next acceptance gate

The included manifest template contains **one target** (TIC 25155310) across five sectors. It is a pipeline smoke test only. It is not a multi-target result and must not be presented as evidence of cross-target generalization.

A scientifically interpretable cohort requires multiple independently selected targets, a documented target-selection plan, product-level provenance, and a prespecified analysis configuration. The cohort should include varied noise and observation-window conditions rather than selecting only high-quality light curves. External catalog labels, if used, must remain separate from the blind search inputs and be scoped to what the catalog actually confirms.

No raw TESS data are committed by this workflow. Keep raw and processed files in the ignored data directories and commit only manifests, code, documentation and approved aggregate results.
