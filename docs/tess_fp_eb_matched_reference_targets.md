# Matched TESS reference targets for the FP/EB confounder cohort

This file documents the three reference targets used in cohort manifest v1.1.
They are matched contexts, not detector labels. The matched-pair retrieval
workflow must verify each reference product in the selected sector before
evaluation is allowed.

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
