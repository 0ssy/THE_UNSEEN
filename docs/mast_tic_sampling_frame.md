# MAST TIC sampling-frame builder

## Purpose

`unseen.mast_tic_sampling_frame` retrieves a reproducible TIC sampling frame
using researcher-supplied stellar filters. It performs a count query first,
then downloads data-only TIC rows in explicit pages. It supports both all-sky
filtered TIC searches and position-constrained filtered TIC searches. Exact
request payloads, raw JSON responses, row counts, and SHA-256 hashes are saved.

This is sampling infrastructure, not a target-selection decision or an
astrophysical labeler. It does not call any target a quiet star.

## Filter input

Supply a JSON array of MAST filter objects. Each object must include
`paramName` and `values` (or an explicit `freeText` expression). For
continuous columns, use a min/max object in the values array. Check the current
[MAST TIC field documentation](https://mast.stsci.edu/api/v0/_t_i_cfields.html)
before choosing filters.

Example only (not an endorsed THE UNSEEN cohort definition):

```json
[
  {"paramName": "Teff", "values": [{"min": 4250, "max": 4500}]},
  {"paramName": "logg", "values": [{"min": 4.4, "max": 5.0}]},
  {"paramName": "Tmag", "values": [{"min": 8, "max": 10}]}
]
```

## Position-constrained matched-candidate example

The repository also includes
`configs/tess_l98_59_matched_control_filters.example.json` and the proposed
screen in [the matched-candidate selection protocol](tess_matched_control_selection_protocol.md).
It uses the public L 98-59 (TIC 307210830) TESS product metadata as a matching
anchor: the TESS Science Support Center tutorial reports RA 124.5319 deg,
Dec -68.3130 deg, TESS magnitude 9.393, effective temperature 3469 K, and
logg 4.9401, with SPOC products in Sectors 2 and 5. The candidate screen uses
a 5-degree cone and broad matching intervals (Teff 3200–3700 K, logg 4.6–5.3,
Tmag 8.4–10.4). These are a predeclared *candidate screen*, not a final control
selection; proximity does not guarantee the same camera/CCD or product quality.

Run it with:

```bash
python -m unseen.mast_tic_sampling_frame \
  --filters-json configs/tess_l98_59_matched_control_filters.example.json \
  --selection-rationale "Predeclared TIC candidate screen matched broadly to L 98-59 stellar parameters and nearby sky field; exclude the anchor and adjudicate all catalogue and product evidence before cohort inclusion." \
  --selection-source-url "https://heasarc.gsfc.nasa.gov/docs/tess/Target-Pixel-File-Tutorial.html; https://mast.stsci.edu/api/v0/pyex.html" \
  --columns "ID,ra,dec,Tmag,Teff,logg,rad,mass,e_Teff,e_logg" \
  --position-ra 124.5319 --position-dec -68.3130 --position-radius 5.0 \
  --exclude-tic 307210830 \
  --output-dir data/raw/mast-l98-59-matched-control-frame
```

The position arguments must be supplied together. `--exclude-tic` can be
repeated to remove known anchor targets from the written candidate frame; the
raw MAST responses remain preserved and the manifest records all exclusions.
For a position-constrained search, the command uses the standard
`Mast.Catalogs.Filtered.Tic` count and `Mast.Catalogs.Filtered.Tic.Rows`
data-only services. It adds a conservative RA/Dec bounding box to the TIC
filters, then applies an exact spherical angular-distance filter locally.
This avoids relying on the separate position-filtered endpoint while retaining
a reproducible cone selection. See the
[official MAST Python API examples](https://mast.stsci.edu/api/v0/pyex.html).

## General all-sky reproduction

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
- `tic_sampling_frame_manifest.json`: filter fingerprint, position, full
  request parameters, excluded TIC IDs, page metadata, timestamps, and hashes.

## Scientific boundaries

A TIC row does not establish that a target has a usable TESS light curve,
independent signal status, or a quiet-star designation. A position-constrained
candidate is not guaranteed to have the same camera, CCD, sector, cadence, or
quality as its anchor. This tool does not cross-match ExoFOP, TOI/CTOI, TCE,
confirmed-planet, or false-positive sources; it does not verify MAST SPOC
products; and it does not run detectors. A target can only enter a final
comparison cohort after independent catalogue review, exact archive-product
verification, predeclared eligibility rules, and independent selection review.
A missing TIC row under a particular query is only a query-scoped catalogue
result, never evidence of physical absence.
