# TESS long-period event-recovery calibration against the TIaRA transfer function

**Protocol status:** exploratory development pilot; not a preregistered confirmatory study  
**Protocol version:** 1.0  
**Project direction:** retained — empirical TESS detection-efficiency calibration for long-period transit events  
**Primary mission/data family:** public TESS-SPOC FFI PDCSAP light curves  
**Pilot cohort:** existing 11-target purposive development sample; not representative

## 1. Research question

For long-period transiting signals in real TESS-SPOC FFI photometric backgrounds, how well does the Kepler-derived incomplete-gamma detection-probability function used by TIaRA predict empirical recovery by a declared TESS event-search procedure, particularly when only one or two transit events are observed?

The period range is deliberately concentrated beyond the ordinary one-sector baseline:

- orbital periods: 30, 60, 120, 240 and 400 days;
- injected depths: 500, 1000 and 3000 ppm;
- transit durations: 2, 4 and 8 hours;
- observed event counts are determined from each target's actual quality-filtered timestamps, not assigned from the nominal period alone.

The objective is to measure transfer calibration on TESS data. It is not to replace injection–recovery, and it does not claim that UERE has a unique capability beyond conventional completeness analysis.

## 2. Why this is the selected direction

Rodel et al. (2024), TIaRA TESS 1, explicitly state that they did not run a full injection-and-recovery detector search because of its computational cost. Instead, TIaRA calculates a signal-to-noise ratio from actual timestamps, the effective number of in-transit samples, the SPOC 2-hour CDPP value and CROWDSAP, then maps that SNR to a detection probability using a Kepler-derived incomplete-gamma curve.

Two especially important details make this a testable calibration question:

1. TIaRA's coefficients for one- and two-transit events are linearly extrapolated in that work because the Hsu et al. (2019) Kepler function did not define those cases.
2. The paper acknowledges that transferring a Kepler-derived detection-and-vetting curve to TESS is subject to pipeline-performance differences.

This leaves a narrow empirical question: do those transferred probabilities agree with recovery measured by a defined TESS event finder on real TESS backgrounds, including one- and two-event cases? The work is a calibration study, not a claim that the event finder itself is novel.

## 3. Relevant prior work and boundary of the contribution

### TIaRA TESS 1 (Rodel et al. 2024)

TIaRA already uses real TESS-SPOC FFI timestamps, target-specific window functions, CDPP2_0, CROWDSAP and injected transit geometry. It estimates detection probabilities rather than running a full search on every injected signal. Its gamma function coefficients for Ntr=1 and Ntr=2 are extrapolated; coefficients for Ntr≥3 are taken from Hsu et al. (2019). The present study tests the transfer curve against empirical event recovery; it does not claim to introduce target-specific sensitivity maps, window functions, or injection–recovery.

### TESS duotransit searches (Hawthorn et al. 2024)

Hawthorn et al. search TESS SPOC FFI light curves for monotransit events using a published monofind procedure, then pair events across observing years to identify duotransits. Their procedure splits light curves at long gaps, flattens each segment with a 48-hour Savitzky–Golay filter, and identifies dips using three consecutive 30-minute cadences below a 3-MAD threshold. Their work establishes a relevant event-finding method and real TESS monotransit/duotransit context. THE_UNSEEN adopts this event criterion as a transparent detector baseline; it does not claim to invent it.

### Explainable Screening of TESS Transit Candidates (Guerra et al. 2026)

This recent study uses physical transit injections on 36 development TESS targets (108 star–injection combinations) and a separate blind BLS period assessment on 18 held-out hosts. Its injection experiment measures recovery of injected periods using a periodic BLS search. It is an important adjacent comparator, but its primary question is observational confounding and explainable screening; its reported injection grid covers 1.5–9.5 day periods. The present pilot targets the distinct long-period regime (30–400 days), stratifies by the actual number of observed events, and compares empirical event recovery with the specific TIaRA Kepler-derived gamma transfer curve. The comparison is about scope and endpoint, not a claim that the 2026 study failed.

### TESS SPOC / TOI pipeline

The SPOC Transiting Planet Search and the QLP BLS search are not single-transit search systems. The TOI catalogue documentation states that their ordinary TCE paths require at least two transit events; single-transit candidates are handled by dedicated efforts and can appear with period zero. This is why the detector used here is explicitly labelled as a monofind-style event finder rather than being represented as SPOC TPS.

## 4. Exact TIaRA model implementation

The code uses the published TIaRA Eq. 6:

\[
\mathrm{SNR} =
\frac{\delta}{1+C}
\frac{\sqrt{N_{\mathrm{trans,eff}}\,\Delta T}}{\sigma}
\]

where:

- \(\delta\) is the injected transit depth as a relative flux fraction;
- \(1/(1+C)\) is the target-flux fraction recorded by SPOC as CROWDSAP;
- \(N_{\mathrm{trans,eff}}\) is the effective in-transit cadence count;
- \(\Delta T\) is cadence in hours;
- \(\sigma\) is the 2-hour CDPP noise from the SPOC FITS header, CDPP2_0, converted from ppm to relative flux.

The effective transit count and SNR are calculated on the original native cadence arrays before event-search binning. Thus, Cycle 1 uses 30-minute cadence and Cycle 3 uses 10-minute cadence in the TIaRA SNR equation; the Cycle 3 data are binned only for the monofind-style event detector. The effective transit count uses the trapezoid approximation described by TIaRA:

\[
N_{\mathrm{trans,eff}} =
N_{\mathrm{full}} + 0.5(N_{\mathrm{ingress}}+N_{\mathrm{egress}}).
\]

The detection probability is:

\[
p_\gamma = c_{N_{\mathrm{tr}}}
\, P\!\left(\alpha_{N_{\mathrm{tr}}},
\frac{\mathrm{SNR}}{\beta_{N_{\mathrm{tr}}}}\right),
\]

where \(P\) is the regularized lower incomplete gamma function. The implementation preserves TIaRA's published coefficients and provenance for each transit-count row. In particular, Ntr=1 and Ntr=2 are marked as TIaRA extrapolations, not as independent Hsu et al. fits.

For targets with multiple FFI products and different CDPP/CROWDSAP values, the code calculates per-product SNR contributions and combines them in quadrature. This is an explicit extension for heterogeneous sector products and must be checked against a single-product calculation before confirmatory use.

## 5. Empirical TESS event-search arm

The pilot uses a monofind-style event detector based on Hawthorn et al. (2024):

1. Read public SPOC FFI PDCSAP flux and quality flags directly from FITS-derived CSV products.
2. Require quality flag exactly zero, matching the existing cohort preprocessor.
3. Preserve the original BTJD timestamps and sector/product provenance.
4. Bin the 10-minute FFI products to 30-minute samples so the 10-minute and 30-minute products use a common event-search cadence.
5. Split each light curve at gaps longer than 2.4 hours.
6. Apply five iterations of a 48-hour Savitzky–Golay flattening procedure.
7. Identify an event when at least three consecutive 30-minute samples are more than 3 raw median absolute deviations below the flattened median.
8. Inject periodic trapezoidal transit signals into the real flux backgrounds. The current development model uses a simple trapezoid with ingress/egress each fixed at 10% of the total duration and omits limb darkening and finite-exposure integration; this is an explicit limitation.
9. Match detected event centres to injected event centres only after the blind search has run.

Signal-level recovery is defined before running the pilot:

- one observed event: at least one injected event is matched;
- two or more observed events: at least two injected events are matched.

This endpoint measures event recovery, not orbital-period recovery or astrophysical validation. The output separately classifies MONO (one event), DUO (two events not split across Cycle 1 and Cycle 3), TRUE_DUO (one event in each cycle), TRIO (three events) and MULTI (four or more events), matching the event-count distinctions in the published TIaRA result tables. The gamma model predicts a detection-and-vetting probability; the monofind-style detector does not reproduce the complete vetting stage. Any disagreement is therefore a detector-specific transfer stress test, not a direct replication of TIaRA's complete pipeline.

## 6. Pilot sample and execution

The first execution uses the existing 11-target THE_UNSEEN development cohort. It is deliberately purposive and is used only to verify archive retrieval, header extraction, injection logic, event matching and output integrity. It is not a random or representative TESS sample.

The retrieval workflow queries all MAST author labels, then admits only the explicit official FFI pipeline provenance labels `SPOC` and `TESS-SPOC`. This avoids silently excluding a valid official FFI product solely because MAST exposes it under one of the two pipeline labels; other authors (including QLP) remain excluded. Every retained product preserves its exact MAST author in the provenance manifest.

The retrieval workflow requests all available public SPOC products (up to 20 per target) in the southern-ecliptic sectors used by the published duotransit search:

- 1800-second products (30-minute FFI; Sectors 1–13, Cycle 1);
- 600-second products (10-minute FFI; Sectors 27–38, Cycle 3).

The FITS header values CDPP2_0 and CROWDSAP are mandatory for the gamma calculation. A product missing either value or lacking verified PDCSAP flux is excluded from the calibration run and reported as an availability/metadata state; it is not labelled as a non-detection.

The default development grid uses five periods, three depths, three durations and three randomized epochs per cell per target. The seed is fixed. The workflow saves raw and processed manifests, checksums, product metadata, injection-level outcomes and aggregate summaries as a GitHub Actions artifact.

## 7. Metrics and uncertainty

The output reports, separately for each observed transit count and event pattern (MONO, DUO, TRUE_DUO, TRIO and MULTI), and compares the gamma transfer with the two fixed-SNR threshold baselines TIaRA records (SNR ≥ 7.3 and SNR ≥ 20):

- number of injection trials and number of distinct target TICs;
- empirical event-recovery fraction;
- mean TIaRA gamma probability;
- empirical-minus-predicted differences for the gamma model and both threshold rules;
- Brier score and log loss for the gamma model and both threshold rules;
- target-cluster bootstrap interval for the empirical-minus-gamma difference.

The bootstrap resamples target TICs as clusters, retaining all trials from each sampled target. Individual injection trials from the same light curve are not treated as independent targets.

The randomized-epoch fraction with at least one in-transit cadence is reported separately as a window-observation probability for each period/depth/duration cell. This is conditional on an injected transiting signal and is not geometric transit probability. It is not multiplied into the conditional event-recovery calibration metrics.

The pilot does not estimate a false-positive rate because it contains injected signals only and has no independently adjudicated signal-free cohort. It does not estimate planet occurrence, geometric transit probability, or physical planet probability.

## 8. Confirmatory-study requirements

The 11-target pilot is not a scientific result. Before a confirmatory run:

1. Expand to a prospectively selected, target-level cohort sampled from public SPOC FFI products, stratified by TESS magnitude, spectral type, CDPP2_0, CROWDSAP and observing baseline.
2. Freeze target selection and product hashes before injecting signals.
3. Use enough targets and injections per period/depth/duration/event-count cell to achieve useful target-cluster uncertainty; perform a precision/power simulation before choosing final sample size.
4. Compare 30-minute and 10-minute cadence strata separately before pooling.
5. Reproduce the TIaRA sensitivity calculation on a subset and verify SNR arithmetic against published machine-readable TIaRA results.
6. Include a second detector comparator (e.g. BLS for multi-event periodic recovery) while keeping event recovery and period recovery as separate outcomes.
7. Review the injection model against realistic limb-darkened, finite-exposure transit profiles; use a physical model before confirmatory claims.
8. Obtain independent astronomer review of the endpoint, detector definition and cohort before opening held-out results.

## 9. Claim boundaries

Allowed after a successful pilot:

- “We implemented and tested an exploratory TESS event-recovery calibration workflow on a purposive development sample.”
- “The workflow compares empirically recovered injected events with the TIaRA Kepler-derived probability curve under a specified TESS event-search procedure.”

Not allowed from the pilot:

- “We have measured TESS population completeness.”
- “We have validated the SPOC pipeline or TIaRA's full detection-and-vetting model.”
- “We have established a new planet or ruled out planets in a target.”
- “THE_UNSEEN outperforms conventional injection–recovery.”
- “The gamma model is calibrated or miscalibrated for all TESS targets.”

## 10. References

1. Rodel, T., Bayliss, D., Gill, S., & Hawthorn, F. (2024), “TIaRA TESS 1: estimating exoplanet yields from Years 1 and 3 SPOC light curves,” *MNRAS*, 529, 715–731. https://doi.org/10.1093/mnras/stae474
2. Hawthorn, F. et al. (2024), “TESS duotransit candidates from the Southern Ecliptic Hemisphere,” *MNRAS*, 528, 1841–1862. https://doi.org/10.1093/mnras/stad3783
3. Guerra, J. et al. (2026), “Explainable Screening of TESS Transit Candidates: Observational Confounding, Controlled Injections, and Independent BLS Evidence,” *Galaxies*, 14(6), 114. https://doi.org/10.3390/galaxies14060114
4. Hsu, D. C. et al. (2019), “Occurrence Rates of Planets Orbiting FGK Stars in the Kepler Field,” *AJ*, 158, 109. https://doi.org/10.3847/1538-3881/ab31ab
5. Guerrero, N. M. et al. (2021), “The TESS Objects of Interest Catalog from the TESS Prime Mission,” *ApJS*, 254, 39. https://doi.org/10.3847/1538-4365/abefe1
6. TESS Science Data Products Description Document, including SPOC CDPP2_0 and CROWDSAP FITS header definitions. https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf
