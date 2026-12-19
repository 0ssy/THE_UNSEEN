# THE UNSEEN — research report draft

**Working title:** Reasoning about Astronomical Non-Detections Under Incomplete Observations  
**Status:** Technical report draft; not externally reviewed or publication-ready for submission.

## Abstract

Astronomical non-detections are ambiguous: a signal may be physically absent, below an instrument's sensitivity, outside the observing window, or obscured by data-quality limitations. THE UNSEEN is an evidence-reasoning benchmark and software framework designed to keep these possibilities distinct, preserve provenance, recommend follow-up observations, and abstain when the available evidence is insufficient. Its current implementation includes synthetic benchmark evaluation, mission adapters, TESS archive evidence checks, and real-light-curve injection-recovery experiments. The present evidence supports an engineering and methodology prototype; it does not yet establish calibrated astronomical performance or population completeness.

## 1. Research question

Can an AI system reason reliably about whether an astronomical signal is detected, not detected within a defined search, unobservable under the available conditions, or unresolved—and can it identify what additional observation would reduce uncertainty?

## 2. Method

THE UNSEEN separates measured observation evidence from detector output and interpretation. The engine records usable observations, observing fraction, sensitivity, noise, event coverage, cadence, gaps, source provenance and search scope. Missing measurements remain unknown. Real-mission thresholds require an explicit mission/instrument profile; synthetic defaults are not transferred to real observations.

The TESS evidence workflow verifies public SPOC product identity, author, exposure, sector, FITS/CSV integrity, flux semantics and QUALITY retention. Exo.MAST TCE records are linked only when target, search identifier and sector context agree. Measurement conflicts are preserved rather than relaxed to force agreement.

## 3. TESS reference material

The frozen eight-target candidate frame was selected using a 10-degree cone around L 98-59 and fixed stellar-parameter cuts. The public SPOC audit verified 147 120-second products across 44 sectors. The exact-context TCE audit processed seven exact-context records, skipped 101 different-context records, and found zero strictly supported same-search candidate links; all seven exact-context records retain measurement-conflict status.

A separate positive reference is TIC 307210830 (L 98-59), whose three transiting planets b, c and d were reported by Kostov et al. (2019) from TESS Sectors 2, 5 and 8. The eight matched-parameter targets remain unresolved candidates; no quiet-star labels are assigned. TIC 272232401 and TIC 359912590 carry rotational-variable catalogue review flags.

## 4. Injection-recovery and robustness

The 11-target real-light-curve injection pilot and ten-epoch replication used 21 public SPOC products with verified PDCSAP_FLUX. The replication evaluated 990 injected trials: 400 exact-period recoveries (40.4%), 160 harmonic aliases (16.2%) and 430 non-recoveries (43.4%). Recovery varied strongly by target and observing-window coverage. These conditional pipeline results are not natural population completeness and do not prove that baseline light curves are signal-free.

Synthetic observation-shift and Bayesian follow-up stress tests are available in the repository. They are not substitutes for real mission calibration.

## 5. Independent detector experiment

A paired comparison between Astropy Box Least Squares and Transit Least Squares has been implemented. Both detectors receive the same processed cadences and period bounds. They are evaluated on the same real light curves and on blind synthetic transit injections into those backgrounds. Each background is also tested under deterministic 20% cadence loss, a central observing gap, first-half baseline truncation, and one-sigma added white noise. Detector disagreements and aliases are retained. The live comparison artifact must be generated and inspected before numerical comparison results can be reported.

## 6. Limitations

- The eight-target matched-parameter frame is not a quiet-star cohort.
- Catalogue non-matches do not establish astrophysical absence or quietness.
- The positive reference is a host-level label, not a label for every TESS event.
- Existing injection experiments are conditional on selected real backgrounds and injected signal distributions.
- The exact-context TCE audit did not produce a strictly supported same-search link.
- Mission-specific completeness and false-alarm calibration are not established.
- External astronomical review has not been completed.
- The live paired-detector comparison remains to be run and independently interpreted.

## 7. Reproducibility

Install the optional comparison dependency and run:

```bash
python -m pip install -e .
python -m pip install "transitleastsquares>=1.32"
python -m unittest discover -s tests -p "test_tess_detector_comparison.py" -v
```

Run `python -m unseen.tess_detector_comparison --manifest PROCESSED_MANIFEST --output RESULTS.json` or dispatch `.github/workflows/tess-paired-independent-detectors.yml` from GitHub Actions to retrieve the frozen target manifest, preprocess public SPOC light curves, run the paired comparison and upload a reproducibility artifact. The artifact preserves raw retrieval metadata, processed data, product hashes, package versions, random seed and per-trial outcomes.

## 8. External review and release

An independent astronomer must complete `docs/external_astronomical_review.md`. The reviewer's identity and judgement cannot be generated by the software team. After review, revise the claims and methods, rerun the frozen protocol, and have the human authors approve authorship, funding, affiliation, data rights and release terms.

## References

- Kostov et al. (2019), *The L 98-59 System: Three Transiting, Terrestrial-size Planets Orbiting a Nearby M Dwarf*, AJ 158, 32. https://doi.org/10.3847/1538-3881/ab2459
- NASA Exoplanet Archive, L 98-59. https://exoplanetarchive.ipac.caltech.edu/overview/L-98-59
- Astropy Box Least Squares documentation. https://docs.astropy.org/en/stable/timeseries/bls.html
- Transit Least Squares documentation. https://transitleastsquares.readthedocs.io/en/stable/Python%20interface.html
