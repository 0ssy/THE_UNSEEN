# MAST TIC sampling-frame builder

## Purpose

`unseen.mast_tic_sampling_frame` retrieves a reproducible TIC sampling frame
using filters supplied by the researcher. It performs a count query first,
then downloads the data-only `Mast.Catalogs.Filtered.Tic.Rows` results in
explicit pages. It saves the exact query payloads, raw JSON responses, row
counts, and SHA-256 hashes.

This is sampling infrastructure, not a target-selection decision or an
astrophysical labeler. The project does not supply default stellar-parameter
cuts because those must be justified for the intended comparison population.

## Input contract

Supply a JSON array of MAST filter objects. Each object must include
`paramName` and `values` (or an explicit `freeText` query). For continuous
columns, MAST expects a min/max object in the values array. Check the current
MAST TIC field documentation before choosing filters.

Example only (not an endorsed THE UNSEEN cohort definition):

```json
[
  {"paramName": "Teff", "values": [{"min": 4250, "max": 4500}]},
  {"paramName": "logg", "values": [{"min": 4.4, "max": 5.0}]},
  {"paramName": "Tmag", "values": [{"min": 8, "max": 10}]}
]
```

## Reproduction

```bash
python -m unseen.mast_tic_sampling_frame \
  --filters-json configs/tess_sampling_filters.example.json \
  --selection-rationale "Researcher-defined stellar-parameter interval; justify against the planned comparison design." \
  --selection-source-url "https://example.org/replace-with-protocol-or-literature-source" \
  --output-dir data/raw/mast-tic-sampling-frame
```

The example source URL is a placeholder and must be replaced. The command
requires a rationale and source reference, limits the maximum number of rows,
and refuses a count/data mismatch or duplicate TIC IDs. It does not download
rows if the initial count exceeds the configured safety limit.

## Output

- `mast_count_response.json`: exact raw count response.
- `mast_tic_rows_page_*.json`: exact raw response for each data page.
- `tic_sampling_frame.csv`: TIC identifiers, returned TIC fields, and the
  declared selection rationale/source reference.
- `tic_sampling_frame_manifest.json`: filter fingerprint, full request
  parameters, page metadata, timestamps, and output hashes.

## Scientific boundaries

A TIC row does not establish that a target has a usable TESS light curve,
independent signal status, or a quiet-star designation. This tool does not
cross-match ExoFOP, TOI/CTOI, TCE, confirmed-planet, or false-positive sources;
it does not verify MAST SPOC products; and it does not run detectors. A target
can only enter a final comparison cohort after independent catalogue review,
exact archive-product verification, predeclared eligibility rules, and
independent selection review. A missing TIC row under a particular query is
only a query-scoped catalogue result, never evidence of physical absence.
