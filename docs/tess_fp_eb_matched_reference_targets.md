# Matched TESS reference targets for the FP/EB confounder cohort

This file documents the three reference targets used in cohort manifest v1.1.
They are matched contexts, not detector labels. The matched-pair retrieval workflow passed for all three reference targets
and their four selected-sector products. Their products remain reference
contexts only and are not supplied as labels to the detector.

| Reference TIC | TOI | Tmag | ExoFOP TESS / TFOPWG disposition | Matched FP/EB target(s) | Required sectors |
|---|---|---:|---|---|---|
| 25155310 | 114.01 | 10.6103 | KP / KP | 349786918 | 4, 5 |
| 198212955 | 1242.01 | 11.5980 | PC / PC | 233681149; 233503636 | 14; 40 |
| 235683377 | 1442.01 | 12.4934 | CP / CP | 237101326 | 56 |

## Source provenance

All rows are from the frozen ExoFOP-TESS TOI CSV snapshot with SHA-256
`0f6cd13e543180f0360e5241cc84aea0801a4bd0ef8924319de9d680a3daf8eb`,
retrieved at `2026-12-14T16:00:19.460589Z`.

- TIC 25155310: TOI 114.01, source CSV row 15; comment `WASP-126 b`.
- TIC 198212955: TOI 1242.01, source CSV row 1259; comment
  `L1 candidate; potential USP; 2 stars in pixel`.
- TIC 235683377: TOI 1442.01, source CSV row 1477; comment `TOI-1442 b`.

The exact source-sector strings, dispositions, magnitudes, and row references
are preserved in
`data/manifests/tess_fp_eb_matched_reference_targets_v1_1.json`.

## Interpretation safeguards

- TIC 198212955 is listed PC/PC in the frozen ExoFOP snapshot. Although the
  prior project pilot carried literature-based planet-host context, this
  cohort does not promote its ExoFOP disposition to a confirmed label. The
  source status and literature context must be reported separately.
- TIC 25155310 and TIC 235683377 are source-listed KP/KP and CP/CP,
  respectively; those host-level dispositions do not label every event or
  cadence in their light curves.
- A reference-target role does not make a target signal-free. No catalogue
  absence, missing product, or absent TCE is interpreted as astrophysical
  absence.
- No reference disposition is supplied to the detector input. It is retained
  for post-run adjudication only.

## Product verification

The public SPOC 120-second products for sectors 4 and 5 of TIC 25155310,
sectors 14 and 40 of TIC 198212955, and sector 56 of TIC 235683377 were
retrieved and verified in workflow run `49340944364`. The product manifest
`data/manifests/tess_fp_eb_matched_pair_products_v1_1.json` records exact
MAST data URIs, product filenames, FITS and extracted CSV hashes, exposure,
rights, author, flux field, and FITS TICID/SECTOR header verification.

TIC 198212955 remains PC/PC in the frozen ExoFOP snapshot. Its source status
is retained alongside any prior literature context; product retrieval does
not promote it to a confirmed-planet label.
