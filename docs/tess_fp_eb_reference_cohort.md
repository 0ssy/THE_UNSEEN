# Provisional TESS false-positive eclipsing-binary confounder cohort

## Purpose and status

This is a frozen, provisional four-target confounder cohort intended to test
whether THE_UNSEEN can recognize source-reported false-positive transit
candidates and distinguish them from matched TESS reference contexts while
recognizing real astrophysical variability and observational limitations.
It is **not** a signal-free negative-control set and is not representative of
the TESS target population.

The current selection is version 1.1, defined in
`data/manifests/tess_fp_eb_reference_cohort_v1_1.json`. The previous v1.0
draft is retained as an audit trail: its proposed shared sectors were not
supported by public 120-second SPOC products for three of the four targets.
The v1.1 selection uses target-side MAST product inventory and source-sector
overlap. The matched-pair product gate has now passed for all four targets,
all three reference targets, and all nine public 120-second SPOC products.
The exact-context TCE CSV/DV XML follow-on audit identity-verified two
target records: TIC 349786918 TCE 1 and TIC 233503636 TCE 1. Both retain the
strict `same_search_context_with_measurement_conflict` status because their
duration differences exceed the predeclared tolerance, although both agree at
the CSV's five-decimal precision and within three reported reference
uncertainties. The strict thresholds were not relaxed. TIC 233681149 (14 TCE
records) and TIC 237101326 (7 TCE records) remain unresolved because their
DVT filename contexts differ from the requested search/sector contexts; this
is not evidence of astrophysical absence. These results establish only
partial archive-record correspondence, not planet confirmation or FP/EB
adjudication. Independent source review and detector evaluation remain
outstanding. Do not begin detector/UERE evaluation until the remaining
identity gaps and independent scientific review are complete.

## Frozen source and archive evidence

The ExoFOP-TESS TOI CSV snapshot was retrieved at
`2026-12-14T16:00:19.460589+00:00`. Its SHA-256 is:

`0f6cd13e543180f0360e5241cc84aea0801a4bd0ef8924319de9d680a3daf8eb`

The source-pool artifact is GitHub Actions run `49328857053`, artifact
`16775073076`, ZIP SHA-256
`292a479ac2d0361d83b3fd75a530bb567afa253d0fa333e2abd5f37b1b35bac2`.
Its retention is 30 days and it expires `2027-01-13T16:00:22Z`; relevant
TOI rows, source comments, dispositions, TESS magnitudes, and sector strings
are copied into the manifest for durable review.

A metadata-only Lightkurve/MAST inventory was run in workflow
`49339585878`, artifact `16782204668`, ZIP SHA-256
`382b8f1d6886a6963ff13e335b9d34611f01fabf74bb33172446d8b7d0b7d35eb9`.
It showed which public 120-second SPOC sectors were actually available for
each FP/EB target. The run used the superseded v1.0 sector requests, so it is
used only as archive-availability evidence, not as a passing product gate.

## Selection rule

Selection required:
- ExoFOP TOI source row with `TFOPWG Disposition = FP` and
  `TESS Disposition = EB`;
- absolute TESS-magnitude difference no greater than 1.0 mag from a matched
  reference target;
- at least one overlapping sector in the candidate's source-sector list and
  target-side public 120-second SPOC MAST inventory;
- an overlapping sector listed for the matched reference target.

The matched-pair workflow must still retrieve and verify exact public 120-second
SPOC products for both sides, including TICID and SECTOR FITS headers, PDCSAP
flux semantics, product provenance, and file hashes. A source-sector list is
not itself proof that a MAST product exists. No detector, BLS,
injection-recovery, or UERE score was used to select the targets.

## Included cases

| TIC | TOI | Tmag | Matched reference | Reference Tmag | Selected shared sector(s) | Source-described confounder |
|---|---:|---:|---|---:|---:|---|
| 349786918 | 2246.01 | 9.9676 | TIC 25155310 (TOI 114.01) | 10.6103 | 4, 5 | Visual binary / nearby eclipsing binary |
| 233681149 | 1340.01 | 10.8037 | TIC 198212955 (TOI 1242.01) | 11.5980 | 14 | Centroid offset to TIC 233681148 / nearby eclipsing binary |
| 237101326 | 4051.01 | 13.0273 | TIC 235683377 (TOI 1442.01) | 12.4934 | 56 | V-shaped event and odd/even depth difference |
| 233503636 | 1871.01 | 11.5906 | TIC 198212955 (TOI 1242.01) | 11.5980 | 40 | Depth-aperture correlation and stellar activity |

The reference-source dispositions are not uniform: TOI 114.01 is listed KP/KP,
TOI 1242.01 is listed PC/PC, and TOI 1442.01 is listed CP/CP in the frozen
ExoFOP snapshot. The matched reference role is not a universal truth label.
In particular, the PC source disposition for TOI 1242.01 must remain visible
alongside any literature context; it must not be silently upgraded to a
confirmed-planet label by this cohort.

The table summarizes source statements and archive selection evidence, not
independent adjudications. The manifests preserve exact source row numbers,
TOI identifiers, source comments, dispositions, TESS magnitudes, source-sector
strings, snapshot hashes, and matching calculations.

## Required gates before evaluation

1. Independently review each FP/EB source row, disposition, and confounder.
2. Retrieve public SPOC products for every target and matched reference in the
   selected sectors; confirm exact TICID and SECTOR from FITS headers.
3. Verify cadence/exposure, pipeline, public rights, quality flags, usable
   cadence, PDCSAP flux semantics, and file hashes.
4. Resolve and inspect relevant TCE/DV evidence without treating a TCE as a
   confirmed planet or a missing TCE/product as astrophysical absence.
5. Investigate the previously observed Exo.MAST RESFILE / MAST product-manifest
   mismatches; do not silently substitute products.
6. Freeze and hash evidence packets before detector/UERE evaluation.
7. Keep catalogue dispositions hidden from detector inputs; use them only for
   post-run adjudication.
8. Report per-target and per-confounder results. Four purposively selected
   targets are not a population-completeness estimate.

## Interpretation boundary

An eclipsing binary or nearby eclipsing binary is not a signal-free target.
These cases contain astrophysical or contamination signals that can mimic
transit candidates. The intended task is evidence reasoning and correct
candidate interpretation, not detection of a flat light curve. A source-
reported FP disposition is a reference label with provenance and uncertainty,
not ground truth established by this project.

## Matched-pair product verification

The matched-pair workflow passed on 2026-12-14 (run `49340944364`, artifact
`16785640248`, ZIP SHA-256
`0bec2b1b67057d446c603044f7eed504cadbd5ec7b92e6d9657604754f2fd725`).
It retrieved and verified five FP/EB target products and four matched-reference
products across the selected sector pairs. All nine products were public,
SPOC-authored, 120-second cadence, and had verified `PDCSAP_FLUX` semantics.
FITS and extracted CSV SHA-256 values are preserved in
`data/manifests/tess_fp_eb_matched_pair_products_v1_1.json`.

FITS `TICID` and `SECTOR` headers were verified for every product. The MAST
search-table `targetid` field was null for all nine products; this optional
metadata field was not treated as proof of identity or as a blocker because
the downloaded FITS headers independently verified the requested TIC and
sector. The complete artifact has 90-day retention; the product hashes and
data URIs are copied into the repository manifest for durable provenance.

This gate does not validate Exo.MAST TCE-to-DV XML identity, determine whether
a catalogue disposition is correct, establish a signal-free negative
control, or evaluate THE_UNSEEN's detector performance.
