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
7. Constructs the exact catalogue-level TCE statistics CSV URL from Exo.MAST TESSDatetime and sector range, then sends a metadata-only HTTP HEAD request to the STScI TCE catalogue endpoint. It does not look for this catalogue-wide CSV in the target-specific observation product manifest.
8. Records all unavailable, unverified, missing, and truncated states without treating them as physical absence.

No candidate rows, XML files, or light curves are downloaded. The CSV availability check uses HEAD and records response metadata only; it does not retrieve the CSV body. The result is an archive metadata and product-availability audit, not a same-candidate measurement audit.

## DVT observation-context validation

For each target-verified Exo.MAST response, the audit parses the DVT observation filename:

`tess<search-id>-s<first-sector>-s<last-sector>-<16-digit-TIC>-<product-pin>_dvt.fits`

It compares the embedded TIC, search identifier, and sector range with the requested target, Exo.MAST `TESSDatetime`, and TCE listing sector range. Each record receives one of these states:

- `same_search_context_file_match`: all three filename fields agree exactly. This verifies the file context only; the DVT filename does not encode the TCE planet number.
- `different_search_context`: one or more of the TIC, search identifier, or sector range differs. The resolved DVR product is retained as an Exo.MAST-returned archive reference, but it is not counted as a same-search file-context match.
- `unparseable_dvt_observation_id` or `missing_dvt_observation_id`: file context cannot be checked.

The summary reports exact-context, different-context, and unverified counts separately, plus per-field mismatch counts. It does not equate a resolved dataURI with a validated TCE linkage. A same-search candidate link still requires XML-level selection of the TCE planet number and measurement consistency checks, as implemented in the separate candidate-linkage audit.

## Status semantics

- `tce_metadata_retrieved`: at least one selected TCE's metadata returned and its TIC identity was verified.
- `no_tce_listed_for_selected_sectors`: the current Exo.MAST TCE listing had no entry overlapping the selected sectors. This is not a non-detection or physical-absence label.
- `listing_unavailable_or_invalid`: the archive listing could not be retrieved or parsed.
- `tce_entries_listed_metadata_unavailable_or_unverified`: entries were listed, but no selected entry yielded verified target metadata.

Per-TCE records separately report DVR XML product resolution and TCE CSV catalogue-endpoint availability. The TCE statistics CSV is a catalogue-level product and is not expected to appear in a target-specific `Observations.get_product_list` manifest. Accordingly, `tce_csv_manifest_status` is `not_applicable_catalogue_level_product`; `tce_csv_archive_head.status` reports the separate HEAD result:\n\n- `available`: the exact catalogue URL returned a successful 2xx response.\n- `not_found_at_query_time`: the exact URL returned HTTP 404 at query time; this is not a non-detection or physical-absence label.\n- `http_error_unverified` or `request_unavailable_or_unverified`: archive availability could not be established.\n- invalid metadata states: no URL was probed because the identifier supplied by Exo.MAST did not pass format validation; `tess_datetime_missing` and `not_probed_metadata_unavailable` distinguish records for which no trustworthy search identifier was available.\n\nThe response records Content-Length, Last-Modified, ETag, and Content-Type when returned. Last-Modified remains product metadata, not first-public-availability evidence. No response body is downloaded.\n\nThe four CSV HEAD summary counters (available, not found, unverified, and not probed) account for the selected TCE records; records without verified Exo.MAST metadata are explicitly counted as not probed rather than silently dropped. Repeated TCE records that share the same TESSDatetime and sector range reuse one HEAD response; `tce_csv_archive_head_unique_url_count` reports the number of distinct catalogue URLs probed, while the four status counters remain record-level. The summary distinguishes TCE-record counts from unique DVR XML product counts. Several TCE entries for the same target/search can resolve to one shared DVR XML product; counting each TCE record as a unique file would overstate product diversity. A missing product or unavailable endpoint is an archive state, not evidence that a planet or signal is absent.

## Scope and limitations

The five targets and sector IDs are copied from the existing reference-diversity engineering pilot. The sample is purposive, small, and not representative. TCE numbers are scoped to their DV search context and may change between pipeline runs. An Exo.MAST RESFILE mismatch is preserved; the audit does not silently replace it with a similar filename. The exact DVT observation ID is used to locate a DVR XML product in the MAST manifest, but the embedded TIC, search identifier, and sector range are checked separately against the requested TCE listing before treating it as a same-search file-context match.

This audit does not establish first public availability, independent candidate validation, planet confirmation, false-positive disposition, observation completeness, calibrated sensitivity, or mission-wide performance. The corrected audit version 0.3.0 completed in GitHub Actions run 49095867710; its metadata-only artifact is 16668721072. Across five targets, all 73 TCE metadata records passed TIC identity verification and all 73 returned DVT observation IDs resolved to five unique DVR XML dataURIs. Only five DVT filenames matched the requested TIC/search/sector file context; 68 were different-context references (65 search-identifier mismatches, 68 sector-range mismatches, zero TIC mismatches). All 73 Exo.MAST RESFILE strings differed from the current MAST manifest filenames, but the DVT observation IDs still resolved to current DVR products. The catalogue CSV HEAD check returned HTTP 200 for all 73 records across 16 unique CSV URLs; zero were not found, unverified, or unprobed. No CSV body or candidate rows were downloaded. Two target lists were capped at 25 entries. These are current endpoint and file-context results, not first-public-availability evidence or same-candidate validation. The one-target CSV/XML measurement-linkage audit remains the only candidate-level fit-consistency example until the multi-target metadata audit is independently reviewed and extended to selected row-level comparisons.
