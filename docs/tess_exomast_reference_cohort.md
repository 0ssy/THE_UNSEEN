# Multi-target Exo.MAST TESS archive reference audit

## Purpose

The first live candidate-linkage integration covers one TESS target, sector, and TCE. This metadata-only audit applies the same Exo.MAST/MAST archive checks to the five targets and selected sectors already used by the reference-diversity TESS pilot.

The manifest intentionally contains only TIC identifiers and sector IDs. Reference-status labels from the injection cohort are not passed to this audit.

## Reproduction

```bash
unseen-audit-tess-exomast-cohort \
  --manifest data/manifests/tess_exomast_reference_cohort.example.json \
  --timeout 20 \
  --max-tce-entries-per-target 25 \
  --output data/processed/uere/tess_exomast_reference_cohort_audit.json
```

For each target, the audit:
1. Retrieves the Exo.MAST TCE listing.
2. Selects TCE listing entries whose sector range overlaps a sector specified in the manifest.
3. Retrieves the TCE-specific metadata for each selected entry.
4. Verifies the returned TIC identity.
5. Queries the MAST product manifest once per target.
6. Resolves the DVR XML product by exact DVT observation identifier plus the DVR XML suffix, preferring an exact RESFILE filename match when one exists.
7. Checks whether the exact TCE statistics CSV filename derived from Exo.MAST TESSDatetime and sector range is present in the MAST product manifest.
8. Records all unavailable, unverified, missing, and truncated states without treating them as physical absence.

No candidate rows, XML files, or light curves are downloaded. The result is an archive metadata and product-availability audit, not a same-candidate measurement audit.

## Status semantics

- `tce_metadata_retrieved`: at least one selected TCE's metadata returned and its TIC identity was verified.
- `no_tce_listed_for_selected_sectors`: the current Exo.MAST TCE listing had no entry overlapping the selected sectors. This is not a non-detection or physical-absence label.
- `listing_unavailable_or_invalid`: the archive listing could not be retrieved or parsed.
- `tce_entries_listed_metadata_unavailable_or_unverified`: entries were listed, but no selected entry yielded verified target metadata.

Per-TCE records separately report DVR XML product resolution and TCE CSV product-manifest availability. A missing product or unavailable endpoint is an archive state, not evidence that a planet or signal is absent.

## Scope and limitations

The five targets and sector IDs are copied from the existing reference-diversity engineering pilot. The sample is purposive, small, and not representative. TCE numbers are scoped to their DV search context and may change between pipeline runs. An Exo.MAST RESFILE mismatch is preserved; the audit does not silently replace it with a similar filename. The exact DVT observation ID is used to locate a DVR XML product in the MAST manifest.

This audit does not establish first public availability, independent candidate validation, planet confirmation, false-positive disposition, observation completeness, calibrated sensitivity, or mission-wide performance. The one-target CSV/XML measurement-linkage audit remains the only candidate-level fit-consistency example until this multi-target metadata audit is independently reviewed and extended to selected row-level comparisons.
