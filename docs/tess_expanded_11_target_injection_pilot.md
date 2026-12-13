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

## Interpretation limits

- This is a purposive engineering stress pilot, not a random or representative sample.
- The six added targets are known TOI/planet hosts. Their status is not supplied to the detector, but this does not make them signal-free negative controls.
- Natural astrophysical signals remain in the light curves and can compete with or alias injected signals.
- Injection recovery measures conditional pipeline recovery on the selected real backgrounds. It is not the fraction of all planets TESS detects, and it is not a calibrated population-completeness estimate.
- Results should be reported by target and by injected configuration; aggregate recovery alone can conceal target heterogeneity.
- Two products per target do not provide independent astrophysical systems when sectors belong to the same TIC.
- No result is considered validated until the live MAST workflow succeeds and its artifact, hashes, exclusions, and per-target metrics are inspected.
