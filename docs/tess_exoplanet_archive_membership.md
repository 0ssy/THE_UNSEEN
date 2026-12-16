# NASA Exoplanet Archive TIC membership cross-check

## Purpose

`unseen.tess_exoplanet_archive_membership` cross-checks a frozen TIC sampling
frame against the NASA Exoplanet Archive's Planetary Systems Composite
Parameters table (`pscomppars`) using its TIC identifier field. It retains
raw TAP CSV responses, exact SQL queries, query timestamps, and SHA-256 hashes.

The Exoplanet Archive documents TAP access to `pscomppars`, and its column
reference defines `tic_id` as the TESS Input Catalog identifier. The
`pscomppars` table contains one composite-parameter row per planet. See the
[Archive TAP guide](https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html)
and [PS/PSCompPars column definitions](https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html).

## Run

Use the output CSV from the MAST TIC sampling-frame builder:

```bash
unseen-audit-tess-exoplanet-archive-membership \
  --candidate-frame data/raw/tess_tic_sampling_frame/v1/tess_tic_sampling_frame.csv \
  --output-dir data/raw/tess_exoplanet_archive_membership/v1 \
  --batch-size 100
```

The tool issues read-only TAP queries in bounded batches, saving each raw CSV
response. It reports every candidate TIC as either present in the queried
PSCompPars rows or unmatched in that exact query snapshot.

## Interpretation and limitations

An unmatched TIC does not mean that no planet exists or that the target is
quiet. The Archive table is a confirmed-planet composite table, not a complete
inventory of TESS candidates, TCEs, false positives, variable stars, or all
possible host aliases. A missing TIC cross-identifier can also prevent a
catalogue match even when a host is known under another identifier.

This is one cross-check in the cohort preparation process. It must be combined
with the ExoFOP TOI/CTOI membership audit, relevant TESS TCE/false-positive
sources, independent target-selection review, and public SPOC product
verification. It does not establish observation coverage, detectability, or
astrophysical absence.
