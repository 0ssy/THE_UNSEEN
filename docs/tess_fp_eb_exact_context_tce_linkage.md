# Exact-context TESS TCE CSV / DV XML linkage audit

## Purpose

This workflow tests archive-record correspondence between a TESS SPOC TCE
catalogue row and its corresponding DV XML product. It is deliberately
restricted to records whose DVT filename context matches the target TIC,
search identifier, and sector range reported by Exo.MAST.

A successful same-search link does **not** confirm a planet, establish a false
positive, or independently validate the astrophysical interpretation.

## Input selection

The workflow rebuilds the Exo.MAST archive audit for the frozen v1.1 FP/EB
target manifest, then processes only records where
`dvt_observation_context.status = same_search_context_file_match` and the
target identity is verified. It downloads the exact TCE CSV URL and MAST DVR
XML data URI already recorded in that audit. It does not construct URLs or
guess filenames.

Records with a different search or sector context are recorded as skipped.
They are not relabelled as non-detections and are not substituted with the
nearest available XML product.

The first v1.0 audit snapshot identified two exact DVT filename-context
matches among 26 TCE metadata records:
- TIC 349786918, TCE 1, search `tess2018206190142`, sectors
  `s0001-s0013`. The v1.1 matched light-curve window is sectors 4 and 5.
- TIC 233503636, TCE 1, search `tess2019199201929`, sectors
  `s0014-s0078`. The v1.1 matched light-curve window is sector 40.

The other 24 records had different DVT filename contexts in that snapshot.
The current workflow recomputes the audit; these counts are not assumed to
remain constant.

## Verification performed

For each exact-context record, the workflow:
1. Downloads the TCE CSV only from the recorded HTTPS
   `archive.stsci.edu/missions/tess/catalogs/tce/` URL and verifies its
   expected filename.
2. Downloads the DVR XML only from the exact MAST `dataURI` resolved by
   DVT observation ID.
3. Parses the selected `planetNumber` from the XML and the TCE planet number
   from the CSV.
4. Compares target TIC, TCE number, sector range, search identifier, MAST
   product filename/data URI, downloaded XML hash, and fit/candidate
   measurements.
5. Preserves measurement conflicts as explicit results. An identity-consistent
   pair with measurement disagreement is not upgraded to a fully supported
   measurement match.

The Exo.MAST request and selected DV header fields are retained in the audit
record so the comparison is reproducible. RESFILE is classified by product
type before comparison: a DVT FITS RESFILE is not compared as though it were
a DVR XML filename.

## Interpretation and stopping rules

- `supported_same_search_candidate_link` means the tested archive records
  satisfy the configured identity and measurement comparisons. It is not
  astrophysical confirmation.
- `same_search_context_with_measurement_conflict` means identity context
  agrees but one or more strict measurements disagree. The conflict must be
  investigated; tolerances are not relaxed to force a match.
- `unresolved` or identity failure means the candidate link is not
  established.
- Different-context records remain unlinked. Archive unavailability or
  context mismatch is not evidence of astrophysical absence.

This workflow does not provide ExoFOP dispositions to the evidence adapters,
does not run THE_UNSEEN's detector/UERE, and does not authorize benchmark
scoring. Independent scientific review and the remaining target-level TCE/DV
identity gaps remain outstanding.

## First v1.1 linkage result (2026-12-14)

The first exact-context linkage run passed its identity-context gate for both
matching records (run `49344199460`, artifact `16785547238`). For both
records, the CSV TCE number, XML `planetNumber`, target TIC, search
identifier, sector range, MAST product data URI, and downloaded XML hash
matched. The all-transits fit was marked converged. Period, epoch, depth,
MES, SES, and observed-transit-count comparisons passed their configured
checks.

Both records retained the strict status
`same_search_context_with_measurement_conflict` because the CSV/XML
all-transits-fit duration difference exceeded the predeclared
`1e-6 hour` strict tolerance:

| TIC | CSV duration (h) | XML duration (h) | Absolute difference (h) | CSV precision |
|---|---:|---:|---:|---:|
| 349786918 | 4.881360 | 4.8813637184 | 0.0000037184 | 5 decimal places |
| 233503636 | 2.075620 | 2.0756167017 | 0.0000032983 | 5 decimal places |

The two values in each row round to the same value at the CSV's five-decimal
precision, and each difference is within three reported reference
uncertainties in the CSV/XML all-transits-fit comparison. The CSV-to-Exo.MAST
header comparison shows the same field values and is classified using that
identical fit comparison's uncertainty evidence. This is a precision-limited
strict-threshold discrepancy, not evidence that the underlying fitted
durations are scientifically different. The strict tolerance and audit
status were **not** relaxed. The linkage workflow reports this precision
diagnostic separately from material or unresolved measurement conflicts.

The result establishes archive-record correspondence for these two TCEs; it
does not establish planet confirmation, validate the ExoFOP FP/EB disposition,
or authorize detector evaluation. The other 21 v1.1 TCE metadata records
remain different-context and unlinked.

## Reproducible v1.1 linkage artifact

The versioned audit run is `49346657805`, artifact `16789187658`, ZIP
SHA-256
`606ef379b88d2926147872bf97a3b014e6a05ff7ccf0c7f0ee951e4683d99a71`.
It rebuilt the Exo.MAST archive audit with audit version
`tess-exomast-reference-cohort-audit-0.4.0`, processed both exact-context
records, skipped 21 different-context records, and passed all identity
checks with zero download/processing errors.

The summary reports:
- 2 identity-context records passed;
- 2 strict duration-threshold discrepancies;
- 2 precision-limited-only measurement records;
- 0 material or unresolved measurement-conflict records;
- 0 fully supported candidate links under the unchanged strict comparison
  status, because the duration field remains outside the configured tolerance;
- detector evaluation not authorized.

The durable record of product URLs, filenames, SHA-256 hashes, identity
checks, duration values, and strict/precision diagnostics is
`data/manifests/tess_fp_eb_exact_context_tce_linkage_v1_1.json`.
