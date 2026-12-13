# Expanded 11-target TESS real-light-curve injection-recovery pilot

## Purpose

This experiment expands the five-target reference-diversity pilot with six independent TIC targets whose selected TESS sectors are documented in published literature. It retrieves at most two public 120-second SPOC light-curve products per target, verifies the flux field, applies the existing declared preprocessing, and runs the same blind BLS injection-recovery experiment.

The six added targets and selected sectors are:

| TIC | Reference | Selected sectors |
|---|---|---|
| 257605131 | TOI-451 | 4, 5 |
| 55650590 | TOI-206 | 1, 27 |
| 259962054 | TOI-203 | 1, 2 |
| 220479565 | TOI-269 | 3, 4 |
| 420112589 | TOI-1452 | 14, 40 |
| 198212955 | TOI-1242 | 14, 40 |

The five original pilot targets remain in the manifest to preserve continuity. Sector selections and literature references are recorded in the manifest and run artifacts. The reference labels are provenance only; they are not supplied to the detector or injection policy.

## Reproduction

The GitHub Actions workflow `.github/workflows/tess-expanded-11-target-injection-pilot.yml` runs the experiment on pull requests touching this manifest/workflow and can also be dispatched manually.

Equivalent local commands:

```bash
python -m unseen.fetch_tess_cohort \
  --target-manifest data/manifests/tess_expanded_11_target_injection_pilot.example.json \
  --output-dir data/raw/tess-expanded-11-target \
  --max-products-per-target 2 \
  --exptime-seconds 120

python -m unseen.preprocess_tess_cohort \
  --manifest data/raw/tess-expanded-11-target/raw_cohort_manifest.json \
  --output-dir data/processed/tess-expanded-11-target

python -m unseen.evaluate_tess_injection_cohort \
  --manifest data/processed/tess-expanded-11-target/processed_cohort_manifest.json \
  --output data/processed/tess-expanded-11-target/injection_recovery_results.json \
  --periods-days 2 4 7 \
  --depths 0.001 0.003 0.005 \
  --injection-durations-hours 2 \
  --epochs-per-configuration 2 \
  --min-period-days 1 \
  --max-period-days 10 \
  --seed 20261221
```

The workflow requires at least seven of the eleven targets overall, including at least four of the six newly added targets, and blocks the experiment if any selected product lacks verified `PDCSAP_FLUX`. Unavailable products and failed downloads are retained as archive states, not non-detections. If the retrieval gate fails, the workflow uploads the retrieval manifest as a diagnostic artifact.

## First live result (2026-12-13)

The first live run completed in GitHub Actions run 49100194917 (artifact 16669539677). All 11 requested targets were retrieved, with 21 public 120-second SPOC light-curve products and no unavailable targets or download errors. All 21 products passed direct FITS-column verification for `PDCSAP_FLUX`. The processed manifest SHA-256 is `a925961e2150a2d8d3f590df4ac69efac31d3501d2bc0a973dd0c38bc69e25e9`; the target manifest SHA-256 is `ada59a494ab5d6d409646c2f4013de086d884efdf8a61d26476d2cb45cc95113`. The durable product-hash and result summary is [tess_expanded_11_target_injection_pilot_2026-12-13_summary.json](../results/real_data/tess_expanded_11_target_injection_pilot_2026-12-13_summary.json).

The run used 198 eligible trials (11 targets × 9 period/depth configurations × 2 random epochs). Results:

| Outcome | Count | Rate |
|---|---:|---:|
| Exact-period recovery | 75 | 37.9% |
| Harmonic alias | 32 | 16.2% |
| Not recovered | 91 | 46.0% |

The 32 aliases comprised 27 half-period aliases and 5 double-period aliases. Seventy-four of the 75 exact-period matches also showed an incremental BLS-power increase over the original-light-curve baseline; one exact-period match did not meet that additional power-change criterion. The baseline had zero exact matches to the injected periods, but this does not establish that the original light curves were signal-free.

### Recovery by target

| TIC | Exact recoveries / 18 | Harmonic aliases | Not recovered | Mean observed-transit fraction |
|---|---:|---:|---:|---:|
| 150428135 | 10 (55.6%) | 6 | 2 | 0.542 |
| 198212955 | 6 (33.3%) | 8 | 4 | 0.072 |
| 220479565 | 10 (55.6%) | 0 | 8 | 0.685 |
| 24265684 | 18 (100%) | 0 | 0 | 0.962 |
| 25155310 | 0 (0%) | 0 | 18 | 0.953 |
| 257605131 | 1 (5.6%) | 0 | 17 | 0.888 |
| 259962054 | 13 (72.2%) | 1 | 4 | 0.886 |
| 307210830 | 8 (44.4%) | 4 | 6 | 0.456 |
| 346418409 | 3 (16.7%) | 5 | 10 | 0.040 |
| 420112589 | 2 (11.1%) | 3 | 13 | 0.069 |
| 55650590 | 4 (22.2%) | 5 | 9 | 0.058 |

Recovery varied markedly by target. In particular, TIC 25155310 had no exact recoveries despite a high mean observed-transit fraction, while TIC 24265684 recovered all 18 trials. These are descriptive results for the tested light curves and injection settings; they are not evidence that either target is physically absent/present or that a detector has a universal sensitivity.

The low mean observed-transit fractions for TIC 198212955, TIC 346418409, TIC 420112589, and TIC 55650590 (approximately 0.04–0.07) occur in the selected two-sector observations separated by long mission gaps. They illustrate why a long elapsed baseline must not be confused with continuous observation coverage. The fraction is an observation-window diagnostic, not a detector sensitivity estimate.

### Recovery by injected configuration

Each configuration contains 22 trials (two random epochs for each of 11 targets).

| Period | Depth | Exact | Harmonic alias | Not recovered |
|---:|---:|---:|---:|---:|
| 2 d | 0.1% | 4 | 3 | 15 |
| 2 d | 0.3% | 5 | 12 | 5 |
| 2 d | 0.5% | 7 | 12 | 3 |
| 4 d | 0.1% | 4 | 1 | 17 |
| 4 d | 0.3% | 12 | 1 | 9 |
| 4 d | 0.5% | 15 | 3 | 4 |
| 7 d | 0.1% | 2 | 0 | 20 |
| 7 d | 0.3% | 10 | 0 | 12 |
| 7 d | 0.5% | 16 | 0 | 6 |

The configuration pattern is consistent with weaker and longer-period injections being harder for this specific BLS pipeline, but the two-epoch cell size is too small for stable estimates. The high 2-day alias count also shows why aliases must not be counted as exact recoveries.

A ten-epoch random-phase replication on the same frozen target manifest and product-selection protocol is being run separately (PR #28). It will reduce phase-sampling noise but will not provide independent target validation.

## Ten-epoch random-phase replication

A second live run completed in workflow run 49100838273 (artifact 16670514610). It reused the same 11 TIC targets and the same 21 120-second SPOC products, but changed the random seed and increased the injection epochs from two to ten per configuration. All 11 targets were retrieved again, all 21 products passed PDCSAP_FLUX verification, and there were no unavailable targets or download errors.

The 21 FITS SHA-256 hashes and all 21 processed CSV hashes were identical between the first and second runs. The data backgrounds and preprocessing therefore remained fixed; the changed results arise from the new random injection epochs/seed. The durable replicate summary is [tess_expanded_11_target_injection_phase_replication_2026-12-13_summary.json](../results/real_data/tess_expanded_11_target_injection_phase_replication_2026-12-13_summary.json).

| Outcome | Two-epoch pilot (198 trials) | Ten-epoch replication (990 trials) |
|---|---:|---:|
| Exact-period recovery | 75 (37.9%) | 400 (40.4%) |
| Harmonic alias | 32 (16.2%) | 160 (16.2%) |
| Not recovered | 91 (46.0%) | 430 (43.4%) |

The 160 replicate aliases comprise 119 half-period, 27 double-period, 7 three-halves-period, and 7 triple-period results. The baseline search again had zero exact matches to injected periods. This does not prove that the original light curves were signal-free.

### Ten-epoch recovery by target

| TIC | Exact recoveries / 90 | Harmonic aliases | Not recovered | Mean observed-transit fraction |
|---|---:|---:|---:|---:|
| 150428135 | 60 (66.7%) | 20 | 10 | 0.532 |
| 198212955 | 33 (36.7%) | 38 | 19 | 0.072 |
| 220479565 | 56 (62.2%) | 0 | 34 | 0.717 |
| 24265684 | 87 (96.7%) | 0 | 3 | 0.963 |
| 25155310 | 0 (0%) | 0 | 90 | 0.938 |
| 257605131 | 14 (15.6%) | 1 | 75 | 0.848 |
| 259962054 | 65 (72.2%) | 12 | 13 | 0.907 |
| 307210830 | 41 (45.6%) | 19 | 30 | 0.446 |
| 346418409 | 14 (15.6%) | 29 | 47 | 0.039 |
| 420112589 | 8 (8.9%) | 22 | 60 | 0.067 |
| 55650590 | 22 (24.4%) | 19 | 49 | 0.060 |

The aggregate exact recovery rate changed by only 2.5 percentage points between runs (37.9% to 40.4%), and the aggregate harmonic-alias rate remained 16.2%. Target heterogeneity persisted: TIC 25155310 had 0/90 exact recoveries, while TIC 24265684 had 87/90. This is evidence of target-dependent recovery under this specific injected signal grid and BLS configuration, not a universal detector sensitivity or population estimate.

The same four widely separated two-sector target bundles continue to have low observed-transit fractions. This is an observation-window effect across long gaps; it must not be recast as low detector sensitivity. The random-phase replication improves phase-sampling precision on these backgrounds, but does not add independent astrophysical targets or negative controls.

## Interpretation limits

- This is a purposive engineering stress pilot, not a random or representative sample.
- The six added targets are known TOI/planet hosts. Their status is not supplied to the detector, but this does not make them signal-free negative controls.
- Natural astrophysical signals remain in the light curves and can compete with or alias injected signals.
- Injection recovery measures conditional pipeline recovery on the selected real backgrounds. It is not the fraction of all planets TESS detects, and it is not a calibrated population-completeness estimate.
- Results should be reported by target and by injected configuration; aggregate recovery alone can conceal target heterogeneity.
- Two products per target do not provide independent astrophysical systems when sectors belong to the same TIC.
- No result is considered validated until the live MAST workflow succeeds and its artifact, hashes, exclusions, and per-target metrics are inspected.
