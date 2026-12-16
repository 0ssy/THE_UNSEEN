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

The same run attempts ExoFOP TOI/CTOI and NASA Exoplanet Archive PSCompPars membership audits. These are catalogue-scoped checks only. A TIC absent from these snapshots is not declared quiet, planet-free, or astrophysically negative.

The next stages must check Exo.MAST TCE listings, false-positive/eclipsing-binary and variability sources, exact public SPOC products and sector coverage. Only after those checks and independent selection review may any subset be frozen as a comparison cohort.

## Reproduction

The workflow is `.github/workflows/tess-l98-59-expanded-control-frame.yml`. The fixed radius and filter values are committed in the workflow and config so the query plan is reproducible. Raw MAST responses, source snapshots, and audit outputs are uploaded as a GitHub Actions artifact.
