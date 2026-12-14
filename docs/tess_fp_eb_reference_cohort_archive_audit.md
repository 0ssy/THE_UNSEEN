# TESS FP/EB reference cohort: v1.0 archive metadata audit findings

## Scope and reproducibility

This is a historical metadata-only audit of the superseded v1.0 draft
`data/manifests/tess_fp_eb_reference_cohort_draft.json`. Its structural
validator reported `valid=true`, four targets, and zero structural errors.
The manifest SHA-256 reported by validator 0.1.0 was:

`32d4542abd2eb39bfb8a32461b4662a636ee06ab3b9dfc0062115ef3dd62379d`

The audit ran on 2026-12-14 at `2026-12-14T16:19:31.571658Z`. Its complete
machine-readable output is retained as GitHub Actions artifact
`tess-fp-eb-reference-cohort-audit-49330837179` (artifact ID
`16777976929`, 90-day retention). It queried Exo.MAST TCE listings and
metadata, MAST observation/product manifests, and catalogue CSV endpoints
using metadata-only HTTP HEAD requests. It did not download TCE CSV rows,
DV XML files, or light curves.

The v1.0 sector choices were later found not to be supported by public
120-second SPOC products for three of the four targets. The product-aware
replacement is
`data/manifests/tess_fp_eb_reference_cohort_v1_1.json`; its matched reference
targets are in
`data/manifests/tess_fp_eb_matched_reference_targets_v1_1.json`. The v1.0
results below remain useful as an audit of Exo.MAST record behaviour, but
must not be read as validation of the v1.1 sector selection.

## Results

| Audit item | Result |
|---|---:|
| v1.0 draft targets | 4 |
| Exo.MAST TCE listings retrieved | 4/4 |
| Listed TCE records | 26 |
| TCE metadata records with target identity verified | 26/26 |
| Unique DVR XML products resolved by exact DVT observation ID | 4 |
| DVT filename contexts matching requested TIC + search + sector range | 2/26 |
| DVT filename contexts from a different search/sector context | 24/26 |
| RESFILE values ending in DVR XML | 25 |
| RESFILE value ending in DVT FITS | 1 |
| Literal RESFILE-to-resolved-DVR-XML filename matches | 0/25 |
| Catalogue CSV URLs responding to metadata-only HEAD | 26/26 |

All four target listings and their TCE metadata were retrieved. Twenty-four
DVT observation contexts differ from the requested TCE search/sector context.
Two DVT filenames match the requested TIC, search identifier, and sector
range. Filename context does not encode the TCE planet number, so neither
record is fully linked to a TCE candidate until the XML's
`planetResults/@planetNumber` is checked against the listing entry.

## Important RESFILE interpretation correction

The first audit report compared every `RESFILE` string directly with a
resolved DVR XML filename. That comparison was too broad: `RESFILE` is not
always a DVR XML pointer. One of the 26 values is a `_dvt.fits.gz` file and
is not comparable to a DVR XML product filename.

For the two exact DVT filename-context matches:
- TIC 349786918: the DVT filename and DVT observation ID agree on TIC,
  search identifier, and sector range. Its RESFILE names a DVT FITS product,
  while MAST resolves the DVR XML by the exact DVT observation ID.
- TIC 233503636: the DVT filename and DVT observation ID agree on TIC,
  search identifier, and sector range. The RESFILE names a DVR XML with a
  different search identifier, while MAST resolves the DVR XML whose filename
  is tied to the exact DVT observation ID.

These are not silent substitutions: the requested DVT observation ID is
explicitly recorded and the MAST product is selected by that exact ID plus
the DVR XML suffix. The literal RESFILE filename mismatch is retained as
provenance, but it does not invalidate an otherwise exact DVT-observation
context match. The other 24 records have different DVT contexts and must not
be treated as the corresponding XML for the requested TCE entries.

The audit code now classifies RESFILE product types before comparing filenames:
DVT FITS values are marked not comparable to DVR XML filenames, while DVR XML
values are compared literally and separately from exact DVT-observation-ID
resolution. This distinction prevents a product-type mismatch from being
reported as a failed DVR XML link.

## v1.0 target-level archive status

| TIC | v1.0 requested sectors | Listed TCE entries | Unique DVR XML products | Exact DVT context matches |
|---|---|---:|---:|---:|
| 349786918 | 1, 2 | 1 | 1 | 1 |
| 233681149 | 14, 15, 16 | 14 | 1 | 0 |
| 237101326 | 14, 15, 16 | 7 | 1 | 0 |
| 233503636 | 14, 15, 16 | 4 | 1 | 1 |

The first target's single TCE entry spans sectors 1–13, not just v1.0's
requested sectors 1–2. The last target's matching DVT context spans sectors
14–78, not just v1.0's requested sectors 14–16. These are broader DV search
contexts, not sector-specific evidence packets.

## Decision and next steps

The v1.0 audit did not authorize detector evaluation. The v1.1 cohort now
selects target sectors supported by target-side public 120-second SPOC MAST
inventory and matches reference targets by TESS magnitude and source-sector
overlap. The v1.1 matched-pair product gate subsequently passed for all four
target/reference pairs and all nine selected-sector products; durable hashes
and data URIs are in
`data/manifests/tess_fp_eb_matched_pair_products_v1_1.json`. This historical
v1.0 audit still does not establish TCE-to-DV candidate identity or authorize
detector evaluation.

1. Independently review all four ExoFOP source rows, dispositions, and
   confounder descriptions.
2. Retrieve exact v1.1 target and reference SPOC products; verify TICID,
   SECTOR, cadence, exposure, public rights, PDCSAP flux semantics, quality
   flags, usable cadence, and hashes.
3. For the two exact DVT-context records only, download the DVR XML selected
   by exact DVT observation ID and verify the XML `planetResults`
   `planetNumber` against the Exo.MAST TCE listing. Keep the RESFILE field
   and its product type in the provenance record.
4. Keep the other 24 different-context records unlinked unless a new exact
   observation/search-context match is independently established.
5. Freeze and hash evidence packets, separate source dispositions from
   detector inputs, and obtain independent review before evaluation.

## Interpretation boundary

These are source-reported FP/EB confounders, not signal-free negative controls
or a representative TESS sample. A TCE listing is an upstream pipeline record,
not a confirmed planet. A missing listing, mismatched context, or unavailable
archive product is an archive state, not evidence of astrophysical absence.
The audit does not evaluate THE_UNSEEN's detection performance or scientific
accuracy.

## v1.1 archive audit rerun

The product-aware v1.1 manifest was audited separately on 2026-12-14 in
workflow run `49344080659`, artifact `16788520390`, ZIP SHA-256
`07d575caa1d548a28b243df27893747438eef42f2867b8d26f4d19a520337b3d`.
The manifest validator passed with four targets and zero structural errors.

| v1.1 audit item | Result |
|---|---:|
| Target listings retrieved | 4/4 |
| Selected TCE entries overlapping the v1.1 sector windows | 23 |
| Target-identity-verified TCE metadata records | 23/23 |
| Unique DVR XML products resolved | 4 |
| Exact DVT filename contexts | 2/23 |
| Different DVT contexts | 21/23 |
| RESFILE values classified as DVT FITS | 1 |
| RESFILE values classified as DVR XML | 22 |
| Literal DVR XML RESFILE filename matches | 0/22 |
| Metadata-only TCE CSV HEAD responses available | 23/23 |
| Unique TCE CSV URLs | 13 |

The two exact DVT context records are:
- TIC 349786918, `s0001-s0013:TCE_1`, search
  `tess2018206190142`. RESFILE names a DVT FITS product, so it is not
  compared with the DVR XML filename; the XML is resolved by exact DVT
  observation ID.
- TIC 233503636, `s0014-s0078:TCE_1`, search
  `tess2019199201929`. RESFILE names a DVR XML with a different search
  identifier, while the DVT observation ID resolves the XML in the exact
  requested search/sector context.

The other 21 records have different DVT filename contexts and remain
unlinked. The 23 CSV HEAD responses prove only that the metadata endpoints
responded; no CSV rows or XML bodies were downloaded by this archive-audit
workflow. The separate exact-context linkage workflow downloads the two
matching CSV/XML pairs and checks the XML planet number and measurement
correspondence. That follow-on gate is still required before using those
records as candidate evidence.
