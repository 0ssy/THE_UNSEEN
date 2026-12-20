# THE UNSEEN scientific validation and release plan

**Status date:** 2026-12-19  
**Status:** Implementation package prepared; live paired-detector run and independent human review remain external acceptance gates.

## 1. TESS reference cohort

The frozen 8-target matched-parameter candidate frame is now paired with a separate positive reference: TIC 307210830 (L 98-59 / TOI-175). Kostov et al. (2019) report three TESS-transiting planets (b, c and d) and observations in Sectors 2, 5 and 8. The NASA Exoplanet Archive currently lists these planets as confirmed. This is a defensible host-level positive reference; it does not label every signal, cadence, or sector as a detection.

The comparison manifest is `data/manifests/tess_l98_59_reference_comparison_v1.json`. It freezes:
- the literature-confirmed positive reference and its precise label scope;
- the eight preselected matched-parameter candidate-pool members;
- the public SPOC sectors selected from the verified inventory;
- catalogue review flags for TIC 272232401 and TIC 359912590;
- the rule that no catalogue non-match is a quiet-star label.

**Control decision:** zero quiet-star controls are currently admitted. The six candidate-pool targets without a listed catalogue flag remain unresolved, not quiet. The two flagged targets remain in the comparison sample but are explicitly excluded from quiet-control consideration: TIC 272232401's catalogue planet association is imaging-discovered rather than a TESS transit confirmation and its VSX match is rotational; TIC 359912590 also has a rotational-variable VSX match. These source-scope decisions do not attribute a specific TESS event to either record. A target-level catalogue screen is not sufficient to prove a star has no astrophysical variability or transiting signal.

Sources:
- Kostov et al. 2019, *The L 98-59 System: Three Transiting, Terrestrial-size Planets Orbiting a Nearby M Dwarf*, AJ 158, 32, DOI: https://doi.org/10.3847/1538-3881/ab2459
- NASA Exoplanet Archive, L 98-59: https://exoplanetarchive.ipac.caltech.edu/overview/L-98-59
- NASA TESS light-curve product tutorial for TIC 307210830: https://heasarc.gsfc.nasa.gov/docs/tess/LightCurveFile-Object-Tutorial.html

## 2. Independent detector comparison

Transit Least Squares (TLS) is installed only in the comparison workflow, keeping the core project dependencies unchanged. Run the comparison with `python -m unseen.tess_detector_comparison`:
- Astropy Box Least Squares (box-shaped transit template);
- Transit Least Squares (limb-darkened physical transit template);
- both algorithms on identical quality-filtered cadences and period bounds;
- baseline searches before injection;
- blind injection trials on the same real light-curve backgrounds;
- exact-period, harmonic-alias and non-recovery classifications after detector output is returned.

No injection truth is passed to either search. All disagreements are retained. TLS and BLS use different templates and have different assumptions; agreement is not equivalent to independent astrophysical confirmation. The comparison workflow is available at `.github/workflows/tess-paired-independent-detectors.yml` and stores the processed inputs, hashes, package versions, and results in one 90-day artifact.

The workflow ran successfully on main on 2026-12-20 ([run 50595824129](https://github.com/0ssy/THE_UNSEEN/actions/runs/50595824129)). It evaluated nine observations, 81 blind injections and 36 robustness perturbations. BLS: 58 exact recoveries, 9 harmonic aliases, 14 non-recoveries. TLS: 67 exact recoveries, 0 harmonic aliases, 14 non-recoveries. Both methods exactly recovered 58 trials. Top-period baseline agreement occurred for 5/9 observations. The L 98-59 reference best-peak check matched planet c for both methods but did not match b or d. These conditional results do not establish population completeness, calibrated false-alarm rates or a complete multi-planet recovery capability. The existing 990-trial, ten-epoch BLS replication is a real-background injection stress experiment, not a second detector and not a signal-free control study. A compact machine-readable summary is at `results/real_data/tess_paired_detector_comparison_2026-12-20_summary.json`; the full artifact is retained by the workflow for 90 days.

References:
- Astropy Box Least Squares documentation: https://docs.astropy.org/en/stable/timeseries/bls.html
- Transit Least Squares documentation: https://transitleastsquares.readthedocs.io/en/stable/Python%20interface.html

## 3. Robustness evidence and limits

Already completed:
- 990 random-phase injection trials on 11 real TESS targets and 21 verified 120-second SPOC products;
- 400 exact-period recoveries (40.4%), 160 harmonic aliases (16.2%), and 430 non-recoveries (43.4%);
- large per-target variation, demonstrating why pooled recovery must not conceal observation-window and target heterogeneity;
- separate synthetic observation-shift/OOD stress tests.

The new paired workflow adds a detector-by-detector real-background injection comparison across the frozen positive-reference and candidate-pool targets. It also applies deterministic robustness perturbations to each real background: 20% random cadence loss, a central observing gap, first-half baseline truncation, and one-sigma added white noise where the baseline scatter is measurable. It records usable cadences, largest gap, paired detector outcomes, and descriptive robust/RMS photometric scatter for each target. Scatter is not used to label a target quiet. These are controlled perturbations of real backgrounds, not new observations or natural-population completeness estimates. Mission generalisation still requires separate Kepler/Gaia product-level validation with compatible detection tasks; the prior Gaia live retrieval was blocked by archive maintenance and yielded no product.

## 4. External astronomical review

The review package is `docs/external_astronomical_review.md`. It contains the questions and evidence an independent astronomer must inspect, and a structured response record. It deliberately contains no invented reviewer, affiliation, approval, or sign-off.

**This gate cannot be completed by software or by the project author reviewing their own work.** An independent astronomer must review and sign the record. Until that happens, the external-review gate remains open and the work must not be described as externally validated.

## 5. Reproducibility and publication

The manuscript-ready technical report is `docs/research_report_draft.md`. Reproduction commands and the frozen comparison manifest are included. Each live run records the processed manifest hash, software versions, cohort scope, detector configurations, seeds, product hashes and exclusions.

Publication/release acceptance requires:
1. the live paired-detector artifact to complete and be inspected;
2. a defensible independent control cohort, if the paper makes negative-control claims;
3. an independent astronomical review record;
4. final author contribution, affiliation, funding, data-rights and release decisions from the human authors.

The report is a draft, not a claim of peer review or publication acceptance.


## 6. Verified post-merge archive audit

The expanded candidate SPOC product audit completed successfully on 2026-12-20 ([run 50594681528](https://github.com/0ssy/THE_UNSEEN/actions/runs/50594681528)). It verified 147 public SPOC 120-second light-curve products across 44 sectors for all eight candidate targets, with no download errors, incomplete inventory/integrity states, or targets lacking a matching public product. This is archive/product verification only. It does not establish quiet-star status, planet-free status, detector completeness, or physical absence. The complete audit and downloaded files are retained in the workflow artifact for 90 days.

## 7. Current release gate

The merged-main regression suite passed on Python 3.10, 3.11 and 3.12 ([run 50595824116](https://github.com/0ssy/THE_UNSEEN/actions/runs/50595824116)). A public independent-review request is tracked in [issue #58](https://github.com/0ssy/THE_UNSEEN/issues/58). The human-review gate remains open; no quiet-star controls are admitted. The repository may be shared as a clearly labelled research-prototype software project, but the technical report must not be described as peer reviewed, publication-ready or externally validated.
