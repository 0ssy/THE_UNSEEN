# Ten-epoch phase replication for the expanded TESS injection pilot

## Protocol

The initial 11-target run used two random injection epochs per target and period/depth configuration. The follow-up repeats the same frozen 11-target manifest, public 120-second SPOC product selection, PDCSAP_FLUX-only requirement, preprocessing quality rule, BLS grid, periods, depths, and duration. It changes only the random seed and increases to ten epochs per configuration (990 eligible trials with all 11 targets).

The dedicated workflow is `.github/workflows/tess-expanded-11-target-injection-replicate.yml`. It requires at least seven retrieved targets overall, including at least four of the six additions, and rejects any product without verified PDCSAP_FLUX.

## Live result

The live run completed in GitHub Actions run 49100838273 (artifact 16670514610). All 11 targets and 21 products were retrieved; all products passed PDCSAP_FLUX verification. There were no unavailable targets or download errors.

- Target manifest SHA-256: `ada59a494ab5d6d409646c2f4013de086d884efdf8a61d26476d2cb45cc95113`
- Raw retrieval manifest SHA-256: `456cd24de6a30549e299c23af2879aa5489f40fbe2c1211b882fa6bbbb1e29fc`
- Processed manifest SHA-256: `e921b5d7bed697c594308e77367f1bc8bc008ea26cfa8f916a2c933365ec9ddd`
- Durable summary: [tess_expanded_11_target_injection_phase_replication_2026-12-13_summary.json](../results/real_data/tess_expanded_11_target_injection_phase_replication_2026-12-13_summary.json)

The replicate produced 990 eligible trials:

| Outcome | Count | Rate |
|---|---:|---:|
| Exact-period recovery | 400 | 40.4% |
| Harmonic alias | 160 | 16.2% |
| Not recovered | 430 | 43.4% |

Alias types were 119 half-period, 27 double-period, 7 three-halves-period, and 7 triple-period.

The initial two-epoch run had 75/198 exact recoveries (37.9%), 32/198 aliases (16.2%), and 91/198 non-recoveries (46.0%). The aggregate exact-recovery rate therefore changed by 2.5 percentage points, while the aggregate alias rate was unchanged. The same 21 FITS SHA-256 hashes and all 21 processed CSV hashes were verified identical between runs; only the injection epoch seed and number of epochs differed.

## Per-target replication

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

The strong between-target differences persist with ten epochs: TIC 25155310 remains at 0/90 exact recoveries, while TIC 24265684 has 87/90. The four lowest-coverage target bundles use two sectors separated by long mission gaps. This is an observation-window diagnostic, not a direct sensitivity estimate.

## Interpretation limits

- This is random-phase replication on the same 11 purposively selected targets, not independent target or mission generalization.
- The six additional targets are known TOI/planet hosts and are not signal-free negative controls.
- Natural astrophysical signals remain in the original light curves and can compete with or alias injected signals.
- Ten random epochs reduce phase-sampling noise but do not create independent astrophysical systems.
- The injection is a box-shaped multiplicative dimming without limb darkening, ingress/egress, or instrument-specific response.
- BLS power is not a calibrated false-alarm probability.
- Recovery rates remain conditional on the selected products, quality filter, cadence, period/depth/duration grid, and BLS search settings.
- The baseline BLS search had zero exact matches to injected periods; this does not establish that original light curves were signal-free.
- The selected sample is not a natural-population completeness estimate.
