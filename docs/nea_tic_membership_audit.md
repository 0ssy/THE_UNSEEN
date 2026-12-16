# NASA Exoplanet Archive TIC membership audit

## Purpose

This command cross-matches a predeclared TESS TIC sampling frame against the
NASA Exoplanet Archive Planetary Systems Composite Parameters table
(`pscomppars`). It queries the TAP service for rows with a TIC identifier and
`pl_controv_flag = 0`, first counting and then retrieving the matching rows.
The exact count/data query responses are preserved and hashed.

PSCompPars contains one composite row per planet and provides a more statistical
view of known planets; it includes a TIC ID column and a flag indicating whether
the planet's confirmation status has been questioned. See the
[NASA Exoplanet Archive table definitions](https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html).

## Reproduction

```bash
python -m unseen.nea_tic_membership_audit \
  --candidate-frame data/raw/mast-tic-sampling-frame/tic_sampling_frame.csv \
  --output-dir data/raw/nea-pscomppars-membership
```

The command queries `pscomppars` using:

```sql
SELECT COUNT(*) AS row_count
FROM pscomppars
WHERE tic_id IS NOT NULL AND pl_controv_flag = 0
```

It then retrieves `pl_name`, `hostname`, `tic_id`, controversy flag,
discovery method/year/facility, and system composition fields. A maximum-row
guard prevents unexpectedly large downloads.

## Output

- `nea_pscomppars_count_response.csv`: raw TAP count response.
- `nea_pscomppars_snapshot.csv`: raw TAP data response.
- `nea_membership_audit.json`: exact queries, hashes, candidate frame hash,
  matched planet records, source row numbers, and interpretation limits.

## Interpretation limits

A match means that the TIC identifier appears in a non-controversial
PSCompPars row in the retrieved archive snapshot. It does not independently
validate any TESS signal or establish that a specific planet transits in TESS.
A non-match is not evidence of no planet, no signal, or a quiet star. TIC
cross-identifiers can be absent or incomplete. The archive table includes
multiple discovery methods, so this is a catalogue membership cross-check,
not a TESS-specific confirmation.

When publishing, cite the NASA Exoplanet Archive PSCompPars table and its
data-set DOI (10.26133/NEA13), and record the actual query date and returned
row count from the generated manifest.
