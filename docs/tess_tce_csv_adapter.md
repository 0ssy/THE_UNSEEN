# TESS SPOC TCE CSV evidence adapter

## Purpose and scope

This adapter converts one selected row from a local MAST TESS SPOC TCE statistics CSV into a standardized UERE evidence case and assessment. It is a candidate-evidence adapter, not a transit detector, planet classifier, completeness estimator, or non-detection catalogue.

A TCE is an upstream pipeline detection. Its presence does not establish that the object is a planet. The adapter therefore emits candidate-reported evidence and does not claim independent validation.

## Schema registry

The checked-in registry is anchored to the exact MAST field-description document and header fingerprints retrieved by the metadata-only schema probe:

- Official field-description URL: https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt
- Field-description SHA-256: `ea9cc7d78173b3e7fdd3d88441e23049efa2be0999b6c953d99b103ea23fd301`
- Supported current sample header: 123 columns, SHA-256 `687f88ba5da170db6f6341673ad45d385f82678413174ed49126e8a7912aa0c5`
- Known legacy sample header: 29 columns, SHA-256 `51de531e000dc94df920016a6b2d9122e78f4481c43ac77d467074c4596f5543`

Only the current 123-column schema has a reviewed mapping in this adapter. The legacy 29-column header is recognized but deliberately rejected because a complete version-matched semantic crosswalk has not been established. Unknown fingerprints are also rejected. Do not infer support from similar-looking column names.

The registry preserves the official source paths, units, and interpretation notes. In particular:

- `tce_period`, `tce_time0bt`, `tce_duration`, and `tce_depth` map to DV all-transits-fit model parameters. They are not silently described as the raw TPS search ephemeris.
- `tce_max_mult_ev` maps to the maximum multiple-event statistic (MES); `tce_model_snr` is a distinct model-fit SNR.
- `tce_num_transits` maps to the observed transit count. It is a count, not an event-coverage fraction.
- `tce_sectors` (sectors observed) and `sectors` (delivery sectors) are preserved separately.

## Reproduction

Select a TCE by its exact archive `tceid`:

```bash
python -m unseen.tess_tce_csv_adapter \
  --csv data/raw/tess_tce_stats.csv \
  --tce-id "EXACT_TCE_ID_FROM_THE_FILE" \
  --source-url "https://archive.stsci.edu/missions/tess/catalogs/tce/EXACT_FILE.csv" \
  --output data/processed/uere/tess_tce_evidence_card.json
```

You can also select a row by its exact TIC identifier and TCE planet number within that exact search/sector CSV:

```bash
python -m unseen.tess_tce_csv_adapter \
  --csv data/raw/tess_tce_stats.csv \
  --tic-id 346418409 \
  --tce-number 1 \
  --source-url "https://archive.stsci.edu/missions/tess/catalogs/tce/tess2019199201929-s0014-s0086_dvr-tcestats.csv" \
  --output data/processed/uere/tess_tce_evidence_card.json
```

Both selectors are required together. The adapter rejects missing or ambiguous matches rather than choosing the first row. TCE planet numbers are interpreted only within the supplied CSV search product; they are not assumed stable across different DV pipeline runs.

For a controlled first-row smoke test, use the zero-based data-row selector:

```bash
python -m unseen.tess_tce_csv_adapter \
  --csv data/raw/tess_tce_stats.csv \
  --row-index 0 \
  --output data/processed/uere/tess_tce_evidence_card.json
```

The adapter hashes the complete local CSV, checks the exact ordered header fingerprint, selects exactly one row by tceid, zero-based row index, or the paired TIC/TCE-number selector, and preserves only a curated set of mapped source fields in the evidence provenance. It does not write the complete raw row to the output. The source URL is recorded only when supplied by the caller; it is never guessed from a filename.

## Evidence semantics and missing information

The adapter sets candidate presence to true because the selected row is a TCE record. It does not infer that a TCE is confirmed. Fitted period, epoch, duration, and depth are promoted to standardized signal fields only when the full-convergence flag is true. Depth additionally requires a finite non-negative value and a finite positive uncertainty. The MES is retained as the upstream detection statistic; it is not treated as an independent validation score.

The CSV row does not provide the observation information needed to reason about non-detections. The following UERE metrics remain unknown:

- observed fraction of the planned observation window;
- calibrated relative sensitivity or injection-recovery completeness;
- normalized observation noise;
- cadence and largest observation gap;
- transit/event-window coverage.

The presence of a transit count, fit SNR, MES, or candidate fit does not fill these fields. No ratio of observed to expected transits is used as a substitute for cadence coverage or sensitivity.

TCE archive products contain detections. This adapter cannot create negative examples or evaluate physical absence. A separate target-level observation dataset and an independently defined search protocol are required for non-detection evaluation.

## Validation

The unit tests use synthetic CSV rows with a test-only schema registry. The GitHub Actions integration workflow downloads one exact public MAST CSV product, adapts one row, verifies the evidence boundaries, and uploads only the resulting evidence card. It does not upload the raw CSV product.

The integration sample is one Sector 1 product and does not establish compatibility with every TCE CSV vintage, sector, pipeline run, or schema. The current schema registry must be expanded only after an exact product header and authoritative field semantics have been reviewed.

## Real archive smoke-test record

The live GitHub Actions integration workflow downloaded the exact MAST Sector 1 TCE statistics CSV and adapted its first data row. The derived, non-raw summary is checked in at [the TIC 24265684 evidence summary](../results/real_data/tess_tce_csv_adapter_tic24265684_sector1_summary.json).

The selected record is TCE ID `00024265684-01` for TIC 24265684. Its converged DV all-transits fit reports a 9.02618-day period, 0.967348-hour duration, and 504.129 ± 124.987 ppm depth. The upstream maximum MES is 8.64574; the distinct all-transits model-fit SNR is 9.952743. The UERE assessment is `signal_detected`, `not_assessed` observation quality, and `candidate_reported_upstream` confidence. All observation-completeness, sensitivity, noise, cadence, gap, and event-coverage metrics remain null. This is one row-level adapter integration test, not independent candidate validation or a scientific performance result.

## Provenance and availability

The evidence card records the source filename and SHA-256, exact source URL when supplied, archive preamble, schema registry version, schema ID, header hash, selected row index, and field mapping. Product `Created Date`, HTTP `Last-Modified`, and local retrieval time are metadata only; none proves first public availability to an analyst.

## References

- MAST TESS TCE archive: https://archive.stsci.edu/missions/tess/catalogs/tce/
- MAST TCE CSV field descriptions: https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt
- TESS Science Data Products Description Document, Rev F: https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf

## 129-column current archive variant

A 2026 current-archive product (`tess2018206190142-s0001-s0096_dvr-tcestats.csv`) has a 129-column header. A metadata-only probe found that it preserves all 123 named columns of the reviewed current schema and adds six columns: `tce_ditco_jra`, `tce_ditco_jra_err`, `tce_ditco_jdec`, `tce_ditco_jdec_err`, `tce_ditco_jsky`, and `tce_ditco_jsky_err`.

The retrieved official `TCE_csv_description.txt` is still the 2021 document (SHA-256 `ea9cc7d78173b3e7fdd3d88441e23049efa2be0999b6c953d99b103ea23fd301`) and does not define those six added fields. The registry therefore reuses the reviewed mapping for the unchanged 123 named columns only. The six added fields are explicitly listed as unmapped and preserved as raw values in the selected evidence card. No Gaia/centroid semantics are inferred from the column names.

## Partial support for the 129-column archive variant

The adapter now recognizes the exact 129-column current-archive fingerprint after verifying that the 123 previously reviewed fields are unchanged and present. It maps only those reviewed fields. The six additional `tce_ditco_j*` columns are explicitly listed as unmapped, retained as raw values for the selected row, and not assigned any semantics because the current official field-description file does not define them. The adapter rejects a registry entry if a column is simultaneously marked mapped and unmapped.
