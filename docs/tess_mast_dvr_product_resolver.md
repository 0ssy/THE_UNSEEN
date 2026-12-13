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
1. Uses the exact DVT filename returned in Exo.MAST `DV Primary Header.dvFileName` to derive its observation identifier, and queries MAST for that identifier plus the exact TIC target.
2. Retrieves product manifests for those observations.
3. First tries an exact `productFilename` match to Exo.MAST `RESFILE`.
4. If `RESFILE` is not itself present, it checks for the exact `_dvr.xml` or `_dvr.xml.gz` product suffix on the DVT observation identifier. It never searches by approximate substring or chooses a similar target/sector product.
5. Requires one unique `mast:TESS/product/...` dataURI whose final filename exactly matches the selected manifest row.
6. Rejects missing, malformed, or ambiguous matches rather than choosing between versions.

The returned metadata includes the exact query target, expected filename, observation count, product manifest fields, and a UTC retrieval timestamp. Current MAST availability is not first-public-availability evidence.

## Live integration

The live Exo.MAST cross-reference workflow follows the TCE 1 metadata for TIC 24265684 / Sector 1. In the first live probe, Exo.MAST `RESFILE` named a compressed XML file with a different timestamp from the DVT observation filename. The MAST product manifest instead exposed an uncompressed `_dvr.xml` product sharing the exact DVT observation identifier and pipeline pin. The resolver records this mismatch and uses only the exact manifest product linked by that observation identifier; it does not claim that the `RESFILE` string itself matched. The workflow then downloads and parses the manifest-selected XML using its exact dataURI, builds the matching current-schema CSV card, and creates a target-level evidence bundle. Raw XML and CSV files are not uploaded as artifacts; only derived evidence cards and manifests are retained.

The target-level bundle still does not itself assert same-candidate identity. A separate candidate-linkage audit now checks exact TIC, TCE number, sector range, search identifier, MAST product URI, downloaded hash, converged all-transits fit, and field-level measurement consistency. Its passing status supports a same-search TCE product link for this one archive example, not astrophysical confirmation. The audit keeps the XML TPS ephemeris distinct from the DV all-transits-fit ephemeris and records the Exo.MAST RESFILE/manifest filename mismatch.
