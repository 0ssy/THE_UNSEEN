# Exact MAST TESS DV XML product resolver

## Purpose

The Exo.MAST TCE metadata endpoint returns the exact Data Validation Results XML filename associated with a target/sector/TCE record in its `DV Primary Header.RESFILE` field. This utility resolves that filename to a MAST `dataURI` by querying the MAST product manifest for the exact TIC target.

It does not construct or guess a MAST URI from the filename.

## Reproduction

```bash
unseen-resolve-tess-dvr-product \
  --tic-id 24265684 \
  --expected-filename "EXACT_RESFILE_FROM_EXOMAST" \
  --output data/processed/uere/tess_mast_dvr_product_resolution.json
```

The resolver:
1. Queries MAST observations for the exact TESS TIC target.
2. Retrieves the product manifest for those observations.
3. Selects only a row whose `productFilename` exactly equals the Exo.MAST `RESFILE`.
4. Requires one unique `mast:TESS/product/...` dataURI whose final filename is identical.
5. Rejects missing, malformed, or ambiguous matches rather than selecting a similar filename.

The returned metadata includes the exact query target, expected filename, observation count, product manifest fields, and a UTC retrieval timestamp. Current MAST availability is not first-public-availability evidence.

## Live integration

The Exo.MAST cross-reference workflow now follows the `RESFILE` returned for TIC 24265684 / Sector 1 / TCE 1, resolves it through the MAST product manifest, and—when the exact product is uniquely present—downloads and parses that XML using the existing exact-dataURI downloader. It then builds the matching current-schema CSV card and a target-level evidence bundle. The raw XML and CSV files are not uploaded as artifacts; only derived evidence cards and manifests are retained.

The bundle still does not assert same-candidate identity. That requires explicit agreement across the Exo.MAST search identifier, TCE number, sector range, DV pipeline task, and product identity. This workflow is an archive integration experiment to establish those fields from the real product.
