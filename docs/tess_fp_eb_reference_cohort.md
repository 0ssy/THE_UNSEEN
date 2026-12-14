# Provisional TESS false-positive eclipsing-binary confounder cohort

## Purpose and status

This is a frozen, provisional four-target confounder cohort intended to test
whether THE_UNSEEN can distinguish a catalogue-reported false transit candidate
from a confirmed planetary interpretation while recognizing real astrophysical
variability and observational limitations. It is **not** a signal-free negative
control set and is not representative of the TESS target population.

The cohort is pending independent scientific review and MAST product
verification. It must not be used for detector/UERE evaluation until those
gates are completed.

## Frozen selection rule

The four targets were selected from the ExoFOP-TESS TOI CSV snapshot retrieved
at `2026-12-14T16:00:19.460589+00:00`. The raw TOI CSV SHA-256 is:

`0f6cd13e543180f0360e5241cc84aea0801a4bd0ef8924319de9d680a3daf8eb`

The corresponding source-pool artifact was GitHub Actions run
`49328857053`, artifact `16775073076`, ZIP SHA-256
`292a479ac2d0361d83b3fd75a530bb567afa253d0fa333e2abd5f37b1b35bac2`.
The artifact is retained for 90? No: its actual GitHub retention was 30 days and
expires `2027-01-13T16:00:22Z`; the manifest records this limitation. The raw
TOI rows' relevant fields and source comments are also copied into the manifest
for durable review.

Selection required both:
- ExoFOP TOI table `TFOPWG Disposition = FP` and `TESS Disposition = EB`;
- absolute TESS-magnitude difference no greater than 1.0 mag from an existing
  reference target, with overlapping TESS sectors.

No THE_UNSEEN detector, BLS, injection-recovery, UERE, or other model score was
used. The sector subset is the matched evaluation window, not the complete
sector history reported by ExoFOP.

## Included cases

| TIC | TOI | Tmag | Matched reference | Shared sectors | Source-described confounder |
|---|---:|---:|---|---|---|
| 349786918 | 2246.01 | 9.9676 | TIC 25155310 | 1, 2 | Visual binary / nearby eclipsing binary |
| 233681149 | 1340.01 | 10.8037 | TIC 198212955 | 14, 15, 16 | Centroid offset to TIC 233681148 / nearby eclipsing binary |
| 237101326 | 4051.01 | 13.0273 | TIC 420112589 | 14, 15, 16 | V-shaped event and odd/even depth difference |
| 233503636 | 1871.01 | 11.5906 | TIC 198212955 | 14, 15, 16 | Depth-aperture correlation and stellar activity |

The table summarizes ExoFOP source statements, not independent adjudications.
The manifest retains the source row number, TOI identifier, exact comments,
dispositions, catalogue snapshot hash, and matching calculation for each TIC.

## Required gates before evaluation

1. Independent reviewer checks each source row, disposition, and confounder.
2. Retrieve MAST observation/product manifests for the frozen TIC-sector set.
3. Verify product identity, cadence, exposure, pipeline, sector, quality flags,
   usable cadence, and file hashes.
4. Resolve and inspect relevant TCE/DV evidence without treating a TCE as a
   confirmed planet or a missing TCE/product as astrophysical absence.
5. Freeze the evidence packet and its hash before any detector/UERE evaluation.
6. Keep the catalogue disposition hidden from the detector/evaluation input;
   use it only for post-run adjudication.
7. Report results per target and confounder class. Do not treat four purposively
   selected targets as a population-completeness estimate.

## Important interpretation boundary

An eclipsing binary or nearby eclipsing binary is not a signal-free target.
These cases are useful because they contain astrophysical or contamination
signals that can mimic transit candidates. The intended task is evidence
reasoning and correct candidate interpretation, not the detection of a flat
light curve. A source-reported FP disposition is a reference label with
provenance and uncertainty, not ground truth established by this project.
