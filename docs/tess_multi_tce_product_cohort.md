# TESS multi-TCE product cohort audit

## Purpose

The five-target Exo.MAST/MAST metadata audit identified four TCE entries for TIC 346418409 whose returned DVT filenames agree with the exact requested TIC, search identifier, and sector range:

- TIC: `346418409`
- Exo.MAST search identifier: `tess2019199201929`
- Sector range: `s0014-s0086`
- Catalogue CSV: `tess2019199201929-s0014-s0086_dvr-tcestats.csv`
- DVT observation ID: `tess2019199201929-s0014-s0086-0000000346418409-00971`
- Listed TCE numbers: 1, 2, 3, and 4

TCE 1 was audited in PR #23. This workflow audits TCE 2, 3, and 4 from the same exact CSV and DV XML product context.

## Workflow

The pull-request workflow `.github/workflows/tess-multi-tce-product-cohort.yml` uses a matrix over TCE numbers 2, 3, and 4. For each TCE it:

1. Queries the exact Exo.MAST TIC/sector/TCE tuple.
2. Checks the returned target identity and DVT filename's embedded TIC, search identifier, and sector range.
3. Resolves the DVR XML product from the current MAST manifest using the returned DVT observation ID.
4. Downloads the selected DVR XML and selects the matching `planetNumber`.
5. Downloads the exact TCE statistics CSV and selects the unique row by the paired TIC identifier and TCE planet number.
6. Builds a target-level CSV/XML evidence bundle and runs the candidate-linkage audit.
7. Requires all identity checks to pass, but reports strict measurement conflicts separately rather than widening tolerances.

Each matrix job uploads only derived evidence cards, product-resolution/download manifests, and the candidate-linkage audit. Raw CSV and XML files are not committed to the repository.

## Interpretation

This is a within-target, within-product multi-TCE consistency cohort. It is not a multi-target validation set and does not establish performance across independent stars, pipeline versions, or TESS sectors generally.

A successful identity audit establishes agreement on the TIC, exact search/sector context, TCE number, MAST product URI, and downloaded XML hash. It does not confirm a planet. Strict measurement-comparison conflicts remain visible even when values are within reported XML fit uncertainties or round to the same CSV decimal representation. Such diagnostics do not change comparison tolerances or the audit status.

TCE numbers are scoped to the exact DV search/product context and must not be assumed stable across pipeline reruns. The DVT filename itself does not encode the selected planet number; the XML `planetNumber` must be checked.

## Reproduction

The workflow runs automatically on pull requests that modify the CSV adapter, DV XML adapter, cross-product bundle, candidate-linkage audit, their tests, or this workflow. The fixed tuple and CSV URL are declared in the workflow file. The generated artifacts contain the exact query tuple and product provenance required to reproduce each result.

## Remaining limitations

- Only the current registered 123-column TCE CSV schema is supported.
- The 29-column legacy schema has no authoritative field crosswalk yet.
- The cohort is one target and one search/sector product, with four TCEs.
- The numeric comparison tolerances remain provisional and pair-specific.
- No independent expert review, mission-wide calibration, or operational validation is implied.
