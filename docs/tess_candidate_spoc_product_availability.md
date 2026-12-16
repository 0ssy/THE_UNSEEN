# TESS candidate-target SPOC product availability audit

## Scope

This audit follows the two TICs retained in the L 98-59 matched-parameter sampling frame:

- TIC 306472525
- TIC 306574570

The target manifest records the exact sampling-frame CSV digest and the ExoFOP TOI/CTOI and NASA Exoplanet Archive PSCompPars snapshot digests used in the initial membership checks. Both TICs were unmatched in those specific snapshots. That status is not a quiet-star, planet-free, or astrophysical non-detection label.

## Reproduction

The workflow `.github/workflows/tess-candidate-spoc-product-availability.yml` runs the existing TESS cohort fetcher against the manifest. It queries public SPOC 120-second light-curve products across all returned sectors, downloads up to 50 products per target, and records exact product filenames, MAST dataURIs, observation IDs, sector metadata, FITS hashes, processed CSV hashes, and flux-column semantics.

It produces a metadata-only `tess_candidate_spoc_product_availability.json` report. The artifact includes the raw retrieval manifest and the summary. If a target has no matching public product, it is recorded as an archive-availability state. A retrieval error remains an error state and blocks a successful audit.

## Interpretation limits

- The query is a current MAST snapshot, not historical proof of when a product first became public.
- Scope is limited to public SPOC 120-second light curves; other cadences, authors, and product types are not assessed.
- The 50-product cap is explicit. If a target has more matching products than the cap, the downloaded product inventory is marked incomplete.
- A missing product or failed download is not a non-detection and is not evidence of astrophysical absence.
- This is a product-availability and provenance check, not a quiet-star certification, detector evaluation, or completeness measurement.
- The target-selection screen is purposive and local to L 98-59; it is not a representative stellar sample.

A later cohort freeze still requires independent review of target-selection criteria, the complete relevant catalogue checks (including TCE and false-positive/variable-star sources), exact sector/product coverage, and a signed-off evidence manifest.

## Exo.MAST TCE archive cross-check

After public SPOC products are retrieved, the same workflow builds a target-specific sector scope from the sectors returned by MAST and queries the Exo.MAST TCE listing for each candidate. It records listing responses, exact TCE entries, target-identity checks, metadata status, DVT observation context, MAST DVR XML manifest resolution, and catalogue CSV HEAD status. It does not download TCE CSV rows or claim that a TCE is a confirmed planet.

A target with no TCE entry for the selected sectors is recorded as `no_tce_listed_for_selected_sectors`. That is a source- and sector-scoped archive state only, not a quiet-star label or an astrophysical non-detection. Targets without a verified public SPOC sector scope are recorded as skipped, not absent.

## XML-level TCE-number correspondence

For any TCE record whose target identity and DVT filename context are verified, the workflow resolves the exact DVR XML dataURI, downloads that product, and invokes the existing XML adapter with the Exo.MAST TCE number as the requested XML `planetNumber`. It then checks that the XML target, selected planet number, exact dataURI, and downloaded-file hash agree.

This establishes an XML-level correspondence between the archive TCE number and the selected DV XML candidate record. It does not independently validate the signal or confirm a planet. The card retains upstream candidate statistics and marks observation coverage, calibrated sensitivity, noise, and event-window coverage as unknown when the XML does not provide them.

## TCE statistics CSV cross-check

When the exact TCE statistics CSV endpoint is available and the DVR XML link has passed, the workflow downloads that CSV, hashes the bytes, and selects the row by exact TIC ID plus TCE number. The adapter accepts only a reviewed schema fingerprint; unknown or known-unsupported legacy schemas are recorded without guessed field mappings.

For a supported schema, the CSV evidence card is compared against the exact Exo.MAST request/header metadata and the downloaded DVR XML using the repository's same-search linkage audit. A `supported_same_search_candidate_link` means the source products agree on the target, TCE number, search identifier, sector range, exact MAST DVR dataURI, file hash, and the audited fit/candidate measurements. It is still a link between pipeline records—not independent validation of a planet.

## Unrecognized TCE CSV schema handling

The first archive-level TCE statistics CSV for TIC 306574570 downloaded successfully, but its 129-column header did not match either reviewed schema fingerprint in the registry. The adapter therefore refused to map it. The workflow now runs the existing metadata-only TCE schema probe against that exact product URL, retrieves the current official field-description document, and compares the candidate header with the reviewed current header. It records the header, column additions/removals, and description hash without reading candidate rows in the probe. A new field mapping will only be added after semantic review against the official description.
