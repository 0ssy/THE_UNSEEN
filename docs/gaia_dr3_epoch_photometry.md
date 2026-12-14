# Gaia DR3 epoch-photometry retrieval and evidence

## Why DataLink is required

Gaia DR3 epoch photometry is not exposed as a normal table through the main Gaia Archive TAP interface. ESA serves it through the Archive DataLink / Massive Data service. The official Gaia DR3 documentation describes the raw per-source array structure, and the flattened INDIVIDUAL/COMBINED serialization provides one measurement per transit and passband. The time axis is BJD in TCB minus 2455197.5 days. See the [ESA Gaia DR3 epoch-photometry data model](https://gea.esac.esa.int/archive/documentation/GDR3/Gaia_archive/chap_datamodel/sec_dm_photometry/ssec_dm_epoch_photometry.html) and the [Astroquery DataLink interface](https://docs.astropy.org/projects/astroquery/en/stable/gaia/gaia.html).

The previous adapter accepted a user-exported CSV and was tested only with fixtures. The new fetcher uses `astroquery.gaia.Gaia.load_data` with `retrieval_type="EPOCH_PHOTOMETRY"`, `data_structure="DATAMODEL_STANDARD"`, `format="csv"`, and `valid_data=False`. It preserves the raw DataLink ZIP, creates a flattened CSV, and records both SHA-256 hashes plus release, retrieval time, product name, row counts, bands, solution IDs, and the exact time convention.

## Reproduction

The integration workflow uses the existing Kepler-10 cross-match Gaia DR3 source ID `2132155017099178624`:

```bash
python -m unseen.fetch_gaia_epoch_photometry \
  --source-id 2132155017099178624 \
  --output-dir data/raw/gaia_dr3_epoch_photometry

python -m unseen.gaia_evidence_adapter \
  --epoch-photometry data/raw/gaia_dr3_epoch_photometry/gaia_dr3_epoch_photometry_2132155017099178624.csv \
  --source-manifest data/raw/gaia_dr3_epoch_photometry/gaia_dr3_epoch_photometry_2132155017099178624_manifest.json \
  --source-id 2132155017099178624 \
  --band G \
  --output data/processed/uere/gaia_kepler10_evidence_record.json
```

The fetcher preserves all DataLink rows, including rows rejected by photometric processing. The evidence adapter then applies its explicit filter (`rejected_by_photometry == false`, finite time, positive finite flux, and positive finite flux error) and records rejected-row counts. It does not filter on variability rejection, because doing so would preselect on a downstream variability classification.

## Live integration status

The first live Kepler-10 DataLink attempt (workflow run 49101601499) returned an ESA-side HTTP 500 with an internal database-connection error. A bounded retry run (49101898066) then ended with a remote disconnect. Neither run returned a DataLink table or an epoch-photometry file. These failures are recorded as archive-service availability errors; they are not evidence that the Gaia source lacks epoch photometry and are not non-detection labels.

The fetcher retries transient request exceptions after 15 and 30 seconds. The integration workflow writes and uploads a status JSON even when retrieval fails, so service errors and source-data availability remain distinguishable. If ESA explicitly serves its maintenance page, the workflow records `archive_maintenance`, skips all data-dependent evidence steps, and completes the software CI job without treating the source as a non-detection. Other retrieval errors still fail the job. A successful live-source validation is only claimed when a DataLink product is actually retrieved, hashed, parsed, and inspected; an archive-maintenance outcome is not a real Gaia product validation.

## Evidence semantics and limitations

- Gaia G/BP/RP photometry is sparse and scanning-law driven; it is not a continuous TESS/Kepler-like light curve.
- `observed_fraction`, `event_coverage`, and `relative_sensitivity` remain unknown. No continuous-window coverage or transit sensitivity is inferred.
- The robust scatter is a descriptive per-transit photometric-variability statistic, not a calibrated transit-search noise or detection threshold.
- No transit search is run and no candidate/non-detection label is supplied by this workflow. A lack of a Gaia epoch product is an archive-availability state, not evidence of physical absence.
- The Gaia DataLink product and its underlying data are subject to ESA/Gaia archive licensing and acknowledgement requirements; the software license in this repository does not relicense the data.
- The workflow artifact is retained for 30 days. The committed result should retain the source ID, retrieval time, archive/CSV hashes, schema, solution IDs, row counts, and assessment, not redistribute raw epoch photometry without checking the applicable data license.

The integration is one real source only. It does not establish Gaia-wide retrieval reliability, mission calibration, cross-mission detector comparability, or agency readiness.
