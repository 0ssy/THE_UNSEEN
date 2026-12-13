# Mission adapters and comparison contract

**Prepared by:** Manus AI

## Scope and status

THE UNSEEN now has mission-specific evidence adapters for the existing TESS pilot, Kepler FITS light-curve products, and Gaia DR3 epoch-photometry exports. All three emit the common `EvidenceCase` structure. The TESS adapter is exercised on the existing pilot and a retrieved Sector 14 SPOC product. The Kepler adapter is exercised on a retrieved Q1 product and generated FITS fixtures. The Gaia adapter is tested with generated CSV fixtures. A new Astroquery-based Gaia DR3 DataLink fetcher and live Kepler-10 source integration workflow are now under validation; until that workflow passes, no real Gaia epoch-photometry product is claimed. A same-target Kepler/TESS descriptive archive pair has been assembled. It does not include a common detector search, and the broader Phase 3 acceptance gate remains incomplete.

The older `build_cross_mission_experiment.py` remains a controlled simulation. Its mission-labelled measurements are not measured Kepler, TESS, or Gaia data and must not be cited as mission performance. Nothing in this document confirms a new astronomical object, establishes a confirmed planet, or implies agency endorsement.

## Mission-specific inputs and measurements

### TESS SPOC pilot

Run the adapter from the repository root:

```bash
PYTHONPATH=src python -m unseen.tess_evidence_adapter
```

It consumes the existing five-sector pilot’s master summary, transit-event CSV, preprocessing manifest, and processed sector light curves. It checks that the measurable-event row count agrees with the summary. It writes a standardized record to `data/processed/uere/tess_candidate_evidence_record.json` and a separate UERE assessment to `data/processed/uere/tess_candidate_evidence_assessment.json`.

The processed input uses PDCSAP-derived relative flux and a strict `QUALITY == 0` selection, as recorded in the project manifest. The adapter derives median cadence and the maximum gap from selected timestamps across all five sectors, so the latter includes inter-sector gaps. For the current pilot it reports 80,954 usable of 91,316 total cadences, an estimated usable exposure fraction of 0.8128, median cadence of 0.0013889 days, maximum gap of 4.6888 days, and fully covered predicted-event fraction of 35/38. These are descriptive values from this specific pilot. The exposure fraction is calculated as usable cadence count times median cadence divided by elapsed time baseline. It is not a planned-window fraction and it is not a substitute for transit-event coverage.

The out-of-transit robust scatter is retained in normalized relative-flux units. Relative sensitivity remains unknown in the adapter because no calibrated injection-recovery sensitivity value is joined to this evidence record. TESS light-curve products contain multiple flux series and quality flags, and cadence/product choices vary across the mission; MAST documents those distinctions and cautions that quality flags require science-case-specific treatment [1] [2]. The pilot’s strict quality-zero filter is a documented project choice, not a universal TESS rule.

The candidate status reflects the existing blind BLS search and its follow-up diagnostics. Those diagnostics are not independent of candidate selection. The case is not marked independently validated, and the adapter does not claim a confirmed planet. The adapter now joins the five product rows from `data/raw/TIC_25155310_mast_search.csv` to sectors using the product filename, and retains each MAST `obs_id`, parent observation ID, filename, `dataURI`, author, rights, exposure, and time range. SHA-256 values cover the archive search table, sanitized provenance JSON, preprocessing manifest, summary, event table, and processed sector CSVs. Public evidence uses project-relative paths. The original unsanitized provenance file is retained only under the ignored `data/private/` directory and must not be copied into a public release.

Run the standardized record through the general UERE ingestion path with:

```bash
PYTHONPATH=src python -m unseen.generalise_evidence \
  --evidence data/processed/uere/tess_candidate_evidence_record.json \
  --output data/processed/uere/tess_candidate_generalised_assessment.json
```

The current end-to-end run reports `signal_detected` as an upstream pipeline candidate and `partially_assessed` observation quality. It does not provide ground truth to the engine and does not establish the candidate’s physical nature.

### Kepler light-curve FITS products

The Kepler adapter reads one or more official light-curve FITS products. It requires a `TIME` column, the requested flux column (default `PDCSAP_FLUX`), and a quality column named `SAP_QUALITY` or `QUALITY`. It selects finite timestamps, positive finite flux, and quality-zero cadences. It uses a positive `TIMEDEL` header value when present; otherwise it estimates cadence from finite timestamp differences. It reports gaps across the full supplied time series, including quarter boundaries. Kepler archive products store `TIME` in BKJD and distinguish long- and short-cadence products; the archive manual documents the FITS columns, file metadata, quality values, and flux products [3] [4].

Example, after obtaining the relevant FITS file(s) from MAST:

```bash
PYTHONPATH=src python -m unseen.kepler_evidence_adapter \
  --light-curve data/raw/kepler/example_lc.fits \
  --target-id 'KIC 1234567' \
  --output data/processed/uere/kepler_evidence_record.json
```

The adapter summarizes median-normalized flux scatter with a robust MAD-based estimator. It does not mask transits or separate stellar variability from instrumental effects. Consequently its noise metric is not declared equivalent to the TESS pilot’s out-of-transit scatter. Event coverage and relative sensitivity remain unknown without an event ephemeris and target-specific injection/recovery calibration.

No detector result is encoded by default. If a separate, documented search has been performed, the caller can provide `--candidate detected` or `--candidate not_detected` together with `--search-scope` and `--detection-method`. A non-detection still does not support absence by itself; the engine has no default Kepler quality thresholds or validated absence profile.

### Gaia DR3 epoch photometry

The Gaia adapter accepts a long-form CSV export with `source_id`, `band`, `time`, `flux`, `flux_error`, and `rejected_by_photometry` fields. Optional `solution_id` values are retained. It filters to one source and one of the G, BP, or RP bands. It excludes rows marked `rejected_by_photometry`, non-finite values, non-positive flux, and non-positive errors. It does not exclude rows based on `rejected_by_variability`; that flag is retained as provenance so the adapter does not silently preselect on a variability outcome. The new `unseen.fetch_gaia_epoch_photometry` command retrieves this flat representation through the ESA Gaia Archive DataLink/Massive Data service using Astroquery `Gaia.load_data` (`EPOCH_PHOTOMETRY`, `DATAMODEL_STANDARD`, CSV, `valid_data=False`). This is necessary because the Gaia DR3 epoch-photometry table is not exposed through the main TAP table interface. The fetcher retains the raw DataLink ZIP, writes the flattened CSV, and records source ID, solution IDs, row/band counts, retrieval time, product name, and SHA-256 hashes. The evidence adapter can accept the generated manifest through `--source-manifest` so the DataLink retrieval provenance is bound to the resulting UERE case.

Gaia DR3 epoch-photometry serialization defines the time, magnitude, flux, flux error, band, and photometry-rejection fields; the epoch times are BJD in TCB minus 2455197.5 days (reference epoch 2010-01-01T00:00:00) [6]. The epoch-photometry product is delivered through the ESA DataLink/Massive Data service rather than the main TAP table interface [11]. Gaia DR3 includes variability analyses and epoch photometry for selected source groups, not uniform high-cadence light curves for every source [5]. Gaia’s scanning law produces sparse, nonuniform sampling, and commanded scans do not guarantee that an observation was actually transmitted or processed [7].

Retrieve one source directly from the Gaia DR3 DataLink service and build its evidence record:

```bash
PYTHONPATH=src python -m unseen.fetch_gaia_epoch_photometry \
  --source-id 2132155017099178624 \
  --output-dir data/raw/gaia_dr3_epoch_photometry

PYTHONPATH=src python -m unseen.gaia_evidence_adapter \
  --epoch-photometry data/raw/gaia_dr3_epoch_photometry/gaia_dr3_epoch_photometry_2132155017099178624.csv \
  --source-manifest data/raw/gaia_dr3_epoch_photometry/gaia_dr3_epoch_photometry_2132155017099178624_manifest.json \
  --source-id 2132155017099178624 \
  --band G \
  --output data/processed/uere/gaia_kepler10_evidence_record.json
```

The source ID is the existing Gaia DR3 cross-match for Kepler-10 recorded in `data/provenance/kepler10_mast_search_20261208.json`. The new live workflow validates this exact source through DataLink; the result is not treated as successful until the workflow artifact is inspected.

The adapter calculates the median interval, maximum gap, and robust scatter of median-normalized per-transit flux. It leaves `observed_fraction`, `event_coverage`, and `relative_sensitivity` unknown. A continuous-window fraction is not inferred without target-specific expected scanning opportunities. The flux-scatter metric is a photometric-variability descriptor, not a calibrated transit-search noise threshold. No signal or non-detection result is included unless a separate search method and scope are supplied.

A Gaia photometric-variability record is not automatically compatible with a TESS or Kepler transit search. Gaia DR3 lists a limited planetary-transit candidate product among its variability results, but that does not make all Gaia epoch-photometry records equivalent to continuous transit surveys [5]. The adapters make no such equivalence claim.

## Cross-mission comparison rules

A `comparison_group_id` groups records for examination; it does not by itself make them a valid paired experiment. The comparator now requires all of the following before describing a group as comparison-eligible:

- At least two mission identifiers are present.
- The `search_scope` strings match and every record declares the same non-empty `scope_definition_id` in provenance.
- The records identify the same target either by identical `target_id` values or by a shared canonical `comparison_target_id` in provenance. When mission catalog identifiers differ, record the cross-match method and source in provenance alongside the canonical ID.
- Any metric range is calculated only if every value is known, every record declares that metric’s semantics, all semantics match exactly, and target identity is compatible.

The comparator may display values for diagnosis when these conditions fail, but it does not difference them or treat their outcome disagreement as a head-to-head result. An explicitly declared scope identifier is not proof that the scientific scopes really match; it is a traceable researcher declaration that still needs scientific justification. Mission-specific thresholds are not inferred from synthetic defaults.

The Kepler and Gaia adapters accept paired `--comparison-group-id` and `--scope-definition-id` options, plus paired `--comparison-target-id` and `--comparison-crossmatch-method` options. The serializer writes the group ID at the record level consumed by UERE and preserves the canonical target and cross-match method in provenance. These fields are not provided by default. Supplying them does not make two searches scientifically comparable unless the actual search procedures and target match support the declaration.

For the current pilot, the TESS scope is a five-sector blind periodic transit-like search over a stated period range. The Gaia adapter’s default scope is descriptive per-transit photometric monitoring without a periodic-transit search result. These scopes are intentionally incompatible. No cross-mission comparison group is asserted for them. Kepler/Gaia fixture tests verify adapter behavior only; they do not demonstrate real-data disagreement or performance.

## Kepler-10 selected-product descriptive comparison

The Lightkurve/MAST queries used `KIC 11904151` with Kepler long cadence and `TIC 377780790` with TESS SPOC 120-second cadence. They returned 15 and 11 public product rows, respectively. The exact filters and product metadata are saved in `data/provenance/kepler10_mast_search_20261208.json`. The target cross-match record links KIC 11904151, TIC 377780790, and Gaia DR3 source 2132155017099178624. [8] [9] [10]

One Kepler Q1 product and one TESS Sector 14 product were downloaded. Their MAST observation IDs, URIs, filenames, reported public rights, retrieval details, and SHA-256 hashes are recorded in the source log and in the product-level evidence provenance. The adapters selected 1,432 of 1,639 Kepler cadences and 17,722 of 19,337 TESS cadences using finite timestamps, finite positive flux, and quality value zero. TESS header provenance includes data release 73 and `spoc-5.0.96-20230729`.

The paired evidence records are `data/processed/uere/kepler10_descriptive_archive_pair.json`; the GeneralisedUERE output is `data/processed/uere/kepler10_descriptive_archive_comparison.json`. Both records encode `signal: null`, and the assessment run had no label file. UERE returned `inconclusive` with `partially_assessed` observation quality for each product. It records `ground_truth_used_during_assessment: false`.

The comparator passed its shared-scope and target-identity gates for the explicitly descriptive archive-product scope. It displayed product-specific usable-exposure estimates of 0.8742 for Kepler Q1 and 0.9167 for TESS Sector 14. It also displayed nominal cadence and largest-gap measurements. Relative sensitivity and event coverage stayed unknown. Cadence counts were not differenced because their metric semantics were not declared as comparable. The normalized-flux MAD scatter is a diagnostic that includes stellar variability and any unmasked transits, as well as pipeline and instrumental effects. None of these product-level differences measures comparative detector performance or establishes a detection/non-detection disagreement.

The raw FITS files remain under the ignored `data/raw/` directory. Reproduce the adapters by retrieving the recorded MAST product URIs, then pass the FITS files and the saved search record to `unseen-kepler-adapter` and `unseen-tess-archive-adapter`. The earlier Gaia service response was a maintenance page, so it did not establish epoch-photometry availability for this source. The new DataLink fetcher targets the correct product service; its live integration workflow must pass before this source is counted as a real Gaia product. A missing or failed DataLink product remains an archive-availability state, not a non-detection.

## Reproducibility and tests

The TESS evidence record contains SHA-256 fingerprints for the MAST search table, sanitized source-provenance JSON, summary, event table, preprocessing manifest, and processed sector files. Kepler product records and Gaia CSV records likewise include input checksums. The tests in `tests/test_mission_adapters.py` exercise the existing TESS pilot and generated Kepler FITS/Gaia CSV fixtures. The comparator regression tests also verify that different target IDs do not yield cross-mission metric ranges unless a shared cross-match identity is supplied.

Run the complete suite after installing `requirements.txt`:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The current suite verifies software behavior. It does not replace archive retrieval provenance, additional real-target experiments, an independent astronomical review, or a mission-specific detection-sensitivity study.

## References

[1]: https://outerspace.stsci.edu/spaces/TESS/pages/14563420/2.0+-+Data+Product+Overview "TESS Archive Data Product Overview"
[2]: https://archive.stsci.edu/hlsp/tess-spoc "TESS-SPOC High-Level Science Product at MAST"
[3]: https://archive.stsci.edu/kepler/manuals/archive_manual.pdf "Kepler Archive Manual"
[4]: https://keplergo.github.io/KeplerScienceWebsite/data-products.html "Kepler and K2 Data Products"
[5]: https://www.cosmos.esa.int/web/gaia/dr3 "Gaia Data Release 3 Contents Summary"
[6]: https://www.cosmos.esa.int/web/gaia-users/archive/historical-help-content "Gaia Archive Epoch-Photometry Serialization Help"
[7]: https://www.cosmos.esa.int/web/gaia/full-mission-scanning-law "Gaia Full-Mission Scanning Law"
[8]: https://archive.stsci.edu/kepler/s_r.html "MAST Kepler Search and Retrieval"
[9]: https://lightkurve.github.io/lightkurve/reference/api/lightkurve.search_lightcurve.html "Lightkurve MAST Search API"
[10]: https://exofop.ipac.caltech.edu/tess/target.php?id=377780790&json "ExoFOP-TESS Kepler-10 Target Record"
[11]: https://gea.esac.esa.int/archive/documentation/GDR3/Gaia_archive/chap_datamodel/sec_dm_photometry/ssec_dm_epoch_photometry.html "Gaia DR3 epoch_photometry data model and DataLink access"
