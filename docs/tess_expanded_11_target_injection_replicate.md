# Ten-epoch phase replication for the expanded TESS injection pilot

## Purpose

The initial 11-target run used two random injection epochs per target and period/depth configuration. That produced 198 trials, useful for a smoke test but too few per target/configuration for stable recovery estimates.

This follow-up repeats the same frozen 11-target manifest, public 120-second SPOC selection, PDCSAP_FLUX-only requirement, preprocessing quality rule, BLS grid, periods, depths, and duration. It changes only the random seed and increases to ten epochs per configuration (990 expected eligible trials when all 11 targets are retrieved). This tests random-phase sensitivity on the same selected backgrounds. It is not a new target cohort, new mission validation, or independent astrophysical sample.

## Reproduction

The dedicated workflow is `.github/workflows/tess-expanded-11-target-injection-replicate.yml`. It requires at least seven retrieved targets overall, including at least four of the six additions, and rejects any product without verified PDCSAP_FLUX.

The fixed settings are periods 2, 4, and 7 days; depths 0.1%, 0.3%, and 0.5%; 2-hour box-shaped injections; ten random epochs per configuration; BLS periods 1–10 days with 1,500 grid points and 1–4 hour durations; period-match tolerance 1%; seed 20261222.

## Interpretation

Compare the replicate with the initial two-epoch run by target and configuration, not only by the aggregate. The same targets and sectors are reused, so this is random-phase replication rather than independent target validation. The selected targets are purposive and include known TOI/planet hosts; they are not signal-free controls. Natural signals remain in the light curves, and BLS power is not a calibrated false-alarm probability. Recovery rates remain conditional on the selected sample and the specified box-injection/BLS pipeline.
