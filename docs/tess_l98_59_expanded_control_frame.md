# Expanded L 98-59 matched-parameter TESS candidate pool

## Why this expansion exists

The initial 5-degree cone, using the same stellar-parameter filters, produced only two TICs after excluding the L 98-59 anchor. Subsequent archive checks found a TCE record for one of those targets. The pool is therefore too small to freeze as a comparison cohort.

This expansion changes only the spatial radius from 5 to 10 degrees. It preserves the original filters:

- Effective temperature: 3200–3700 K
- Surface gravity: 4.6–5.3
- TESS magnitude: 8.4–10.4
- Centre: RA 124.5319°, Dec −68.3130°
- Excluded anchor: TIC 307210830

The workflow performs a count-first MAST TIC query, retains the raw count and paged-row responses, checks count/row agreement and duplicate TIC identifiers, applies an exact spherical cone filter, and hashes the resulting CSV and query responses.

## Source adjudication

The same run attempts ExoFOP TOI/CTOI, NASA Exoplanet Archive PSCompPars, and VizieR catalogue membership audits against the published MAST TESS-EBs v1.0 catalogue. TESS-EBs v1.0 is a catalogue of eclipsing-binary systems found in TESS 2-minute light-curve files from Sectors 1–26; MAST reports about 4,580 systems and preserves multiple ephemeris rows for a TIC. The catalogue is not a complete EB census. A non-match is not evidence that a target is not an eclipsing binary or is astrophysically quiet.

Sources: [MAST TESS-EBs HLSP](https://archive.stsci.edu/hlsp/tess-ebs), [Prša et al. 2022, DOI 10.17909/t9-9gm4-fx30](https://doi.org/10.17909/t9-9gm4-fx30).

The next stages must check Exo.MAST TCE listings, broader false-positive and variability sources, exact public SPOC products and sector coverage. Only after those checks and independent selection review may any subset be frozen as a comparison cohort.

## Reproduction

The workflow is `.github/workflows/tess-l98-59-expanded-control-frame.yml`. The fixed radius and filter values are committed in the workflow and config so the query plan is reproducible. Raw MAST responses, source snapshots, and audit outputs are uploaded as a GitHub Actions artifact.

## First expanded-frame source audit (16 December 2026)

The count-first MAST query returned 13 TIC rows. Nine fell inside the exact 10-degree spherical cone; the L 98-59 anchor was excluded, leaving eight unique candidate TICs. The frozen frame is sorted by numeric TIC ID to avoid changes in the output hash caused only by MAST row-order variation.

The retrieved ExoFOP TOI and CTOI snapshots contained no matching rows for these eight TICs. The NASA Exoplanet Archive PSCompPars snapshot contained one TIC match, TIC 272232401, associated with COCONUTS-2 b. Its discovery method is listed as imaging, so this is a known catalogue association, not a TESS transit confirmation. The retrieved TESS-EBs v1.0 table contained 4,584 signal rows for 4,578 unique TICs and no matches among the eight candidates.

These are source- and snapshot-scoped membership results only. In particular, 0/8 TESS-EBs matches does not establish that the candidates are EB-free: the v1.0 catalogue covers only 2-minute TESS light curves from Sectors 1–26 and is not a complete EB census. The workflow now creates a unified per-target adjudication report only when all three source audits refer to the exact same candidate-frame SHA-256. It assigns no quiet-star or astrophysical-absence labels.

The reproducible summary of this run, including the exact candidate-frame hash, query-response hashes, source snapshot hashes, per-target membership states, and interpretation limits, is preserved at [`results/real_data/tess_l98_59_expanded_candidate_source_adjudication_2026-12-16.json`](../results/real_data/tess_l98_59_expanded_candidate_source_adjudication_2026-12-16.json).

The eight TICs are 262710157, 272232401, 287488930, 306472525, 306574570, 349374765, 358168697, and 359912590. TIC 272232401 is the sole PSCompPars match and is associated with COCONUTS-2 b, discovered by imaging. It remains flagged for human review; it is not interpreted as a transit candidate.

## AAVSO VSX variable-star screen

The expanded candidate workflow also performs a 5-arcsecond positional cross-match against the AAVSO International Variable Star Index (VSX), VizieR table `B/vsx/vsx`. Each match retains the VSX identifier, variability flag/type, period and angular separation when supplied by the source table. A positional match is a review flag, not proof of source identity or that the variable caused a TESS signal. A non-match within 5 arcseconds is not evidence that the target is non-variable.

The VSX audit is joined into the unified per-target source adjudication only when its candidate-frame SHA-256 matches the MAST, ExoFOP, PSCompPars and TESS-EB audit inputs exactly. The output records the selected VizieR mirror, match radius, and a hash of the per-target query responses. See the [AAVSO VSX catalogue](https://vsx.aavso.org/) and [VizieR B/vsx](https://vizier.cfa.harvard.edu/viz-bin/VizieR-3?-source=B/vsx/vsx).

### First VSX results (16 December 2026)

The successful 5-arcsecond VSX screen found two positional records:

| TIC | VSX record | Type | Period | Separation |
|---|---|---|---:|---:|
| 272232401 | ASAS J074912-7641.9 | ROT | 2.827 d | 0.109 arcsec |
| 359912590 | Gaia DR3 5250413836504584576 | ROT | Not listed | 0.0126 arcsec |

TIC 272232401 is also the sole PSCompPars TIC match (COCONUTS-2 b, imaging discovery). These associations are retained as catalogue review flags. They do not demonstrate that either variable caused a TESS candidate or that a particular transit-like event is false. The other six TICs had no VSX entry within 5 arcseconds in this query; they are not thereby classified as non-variable.

The frozen JSON summary now includes the VSX response hash and per-target matches alongside the ExoFOP, PSCompPars and TESS-EBs evidence.

## Frozen candidate frame for public SPOC product verification

The eight TICs are now preserved in `data/manifests/tess_l98_59_expanded_candidate_frame_2026-12-16.csv` with the original candidate-frame SHA-256. The matching target manifest is `data/manifests/tess_l98_59_expanded_spoc_product_cohort_2026-12-16.json`. It retains the catalogue review flags and the selection rationale; it does not label any target as quiet or as a control.

The dedicated workflow `.github/workflows/tess-l98-59-expanded-spoc-product-audit.yml` retrieves current public SPOC 120-second products for every listed TIC, with a cap of 100 products per target. The validator rejects a truncated inventory, a target-manifest or candidate-frame hash mismatch, a TIC-set mismatch, missing or hash-mismatched FITS/CSV files, non-public rights, non-SPOC author metadata, incorrect exposure, or unverified flux/QUALITY semantics. An unavailable target is recorded as an archive-availability state and is not treated as an astronomical non-detection.

The workflow artifact contains the raw MAST retrieval manifest, downloaded FITS files, normalized CSVs, and a per-target sector/product integrity report. A successful product audit establishes only that the queried public products and their provenance were verified; it does not establish signal absence, quiet-star status, or TCE completeness.

### Public SPOC product audit result (16 December 2026)

**Status: completed.**

The frozen eight-target candidate pool has **147 verified public SPOC 120-second products across 44 sectors**. All eight targets had complete product inventories under the 100-product cap. There were no unavailable targets, download errors, truncated inventories, or FITS/CSV integrity failures. Every product passed the checks for public data rights, SPOC author, 120-second exposure, product data URI, sector identifier, FITS SHA-256, normalized CSV SHA-256, direct PDCSAP/SAP flux semantics, and preserved QUALITY column.

| TIC | Verified products | Sectors |
|---|---:|---|
| 262710157 | 8 | 10, 11, 12, 36–39, 90 |
| 272232401 | 27 | 3, 4, 6, 7, 10–13, 27, 30, 33–34, 36–39, 61, 63–64, 66–67, 87–88, 90, 93–94, 97 |
| 287488930 | 18 | 3, 6, 10–13, 30, 33, 36, 38–39, 63–66, 87, 90, 93 |
| 306472525 | 21 | 27–39, 87–90, 93–96 |
| 306574570 | 28 | 2–3, 5–10, 13, 27–33, 35–39, 87–90, 93–94, 96 |
| 349374765 | 40 | 1, 3–11, 13, 27–31, 33–39, 61, 63–69, 87–88, 90, 93–98 |
| 358168697 | 4 | 36–37, 89–90 |
| 359912590 | 1 | 90 |

The durable summary with candidate-frame, target-manifest, raw-retrieval-manifest and artifact hashes is [`results/real_data/tess_l98_59_expanded_spoc_product_availability_2026-12-16.json`](../results/real_data/tess_l98_59_expanded_spoc_product_availability_2026-12-16.json). The full FITS/CSV evidence is in the [GitHub Actions run artifact](https://github.com/0ssy/THE_UNSEEN/actions/runs/49760065555), retained for 90 days.

This result establishes current public product availability and verified product provenance for the queried scope. It does **not** establish event-window coverage, completeness of Exo.MAST TCE listings, transit recovery, detection sensitivity, quiet-star status, or absence of astrophysical signals.
