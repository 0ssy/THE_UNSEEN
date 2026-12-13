# Expanded independent-target TESS Exo.MAST/MAST archive cohort

## Purpose

The original five-target metadata audit was deliberately small and reused the TESS reference-diversity engineering pilot. This expanded cohort adds six independent TIC targets whose TESS sector coverage is documented in published literature. The audit remains metadata-only: it asks what Exo.MAST and MAST currently expose for the selected targets/sectors, not whether a planet is present or absent.

The expanded manifest is:

    data/manifests/tess_exomast_expanded_reference_cohort.example.json

It contains 11 targets: the five original pilot targets plus six literature-selected targets.

## Added target selection

| TIC | TOI | Selected TESS sectors | Sector-coverage reference |
|---|---|---|---|
| 257605131 | TOI-451 | 4, 5, 31 | [Barragán et al., MNRAS](https://academic.oup.com/mnras/article/546/2/stag087/8425381) |
| 55650590 | TOI-206 | 1–13, 27–39 | [Giacalone et al. 2022, AJ 163, 99](https://doi.org/10.3847/1538-3881/ac4334) |
| 259962054 | TOI-203 | 1, 2 | [NEMESIS I](https://doi.org/10.3847/1538-3881/ab27be) |
| 220479565 | TOI-269 | 3, 4, 5 | [NEMESIS I](https://doi.org/10.3847/1538-3881/ab27be) |
| 420112589 | TOI-1452 | 14–17, 19–26, 40, 41, 47 | [Cadieux et al. 2022, AJ 164, 96](https://doi.org/10.3847/1538-3881/ac7cea) |
| 198212955 | TOI-1242 | 14–26, 40, 41 | [Giacalone et al. 2022, AJ 163, 99](https://doi.org/10.3847/1538-3881/ac4334) |

The sector IDs are used only to select overlapping Exo.MAST TCE listing entries. Literature TOI/planet dispositions are not supplied to the audit as labels.

## Reproduction

    unseen-audit-tess-exomast-cohort \
      --manifest data/manifests/tess_exomast_expanded_reference_cohort.example.json \
      --timeout 20 \
      --max-tce-entries-per-target 25 \
      --output data/processed/uere/tess_exomast_expanded_reference_cohort_audit.json

The GitHub Actions workflow at .github/workflows/tess-exomast-expanded-reference-cohort.yml runs the same metadata-only procedure as the original five-target audit. It verifies target identity, retrieves TCE-specific metadata, resolves DVR XML products by DVT observation ID, validates DVT filename context, and sends HEAD requests to the exact catalogue-level TCE CSV URLs. It does not download CSV bodies, candidate rows, XML files, or light curves.

## Interpretation

This is a purposive 11-target archive-coverage cohort, not a random sample. The six new targets were selected because independent literature documents their TESS sector coverage; this does not guarantee that Exo.MAST lists TCEs in every selected sector or that MAST exposes a matching current DVR XML product.

The audit must keep these states distinct:

- no TCE listed for selected sectors;
- TCE listing present but metadata unavailable or target identity unverified;
- TCE metadata retrieved and TIC identity verified;
- DVT filename matches the requested TIC/search/sector context;
- DVR XML product resolved in the MAST manifest;
- catalogue-level CSV URL returns a successful HEAD response.

None of these archive states is a physical-absence or non-detection label. A resolved dataURI is not same-candidate validation. A same-search candidate link still requires XML-level planet-number selection and the separate CSV/XML measurement audit.

The original five-target result remains a separate baseline in the existing report. The expanded result will be recorded independently so changes in cohort membership and archive coverage remain reproducible.

## First live 11-target archive result

The expanded live workflow completed on 2026-12-13 in GitHub Actions run 49099766508 (artifact 16669769968). The durable aggregate and per-target summary is checked in at [tess_exomast_expanded_reference_cohort_2026-12-13_summary.json](../results/real_data/tess_exomast_expanded_reference_cohort_2026-12-13_summary.json). The run queried all 11 targets and returned 137 selected TCE listing entries. Target identity was verified for all 137, and Exo.MAST metadata was retrieved for all 137.

The archive audit resolved 137 TCE records to 11 unique DVR XML dataURIs. However, only 13 of 137 DVT filenames matched the requested TIC/search/sector context; 124 records referred to a different search and/or sector context (82 search-identifier mismatches and 124 sector-range mismatches, with no target-ID mismatches). The 13 exact file-context matches were distributed across TIC 24265684 (1), TIC 346418409 (4), TIC 257605131 (1), TIC 55650590 (1), TIC 259962054 (1), TIC 420112589 (4), and TIC 198212955 (1). The other four targets had no exact context matches in this run.

A catalogue-level HTTP HEAD request found 135 of 137 CSV endpoints available across 34 unique URLs. Two requests remained unverified due to HTTP errors; none returned a confirmed not-found result. This establishes current endpoint availability only, not historical first-public availability. All 137 Exo.MAST RESFILE strings differed from the filenames returned by the current MAST product manifest; the audit retained this mismatch and resolved products through DVT observation IDs instead of silently treating RESFILE as authoritative.

| TIC | TCE records returned | Exact DVT file-context matches | Different context | CSV HEAD available / unverified | Listing capped at 25? |
|---|---:|---:|---:|---:|---|
| 25155310 | 13 | 0 | 13 | 13 / 0 | No |
| 307210830 | 25 | 0 | 25 | 25 / 0 | Yes |
| 150428135 | 25 | 0 | 25 | 25 / 0 | Yes |
| 24265684 | 1 | 1 | 0 | 1 / 0 | No |
| 346418409 | 9 | 4 | 5 | 9 / 0 | No |
| 257605131 | 6 | 1 | 5 | 6 / 0 | No |
| 55650590 | 12 | 1 | 11 | 12 / 0 | No |
| 259962054 | 2 | 1 | 1 | 2 / 0 | No |
| 220479565 | 9 | 0 | 9 | 9 / 0 | No |
| 420112589 | 20 | 4 | 16 | 19 / 1 | No |
| 198212955 | 15 | 1 | 14 | 14 / 1 | No |
| **Total** | **137** | **13** | **124** | **135 / 2** | **2 targets capped** |

The two capped targets (TIC 307210830 and TIC 150428135) have truncated TCE listing counts; their returned counts are not complete archive totals. The 11 unique DVR XML products are metadata resolutions only: this workflow did not download or parse XML bodies, candidate CSV rows, or light curves. An exact DVT filename-context match still does not establish the selected planet number inside the XML or a same-candidate link. These results are an archive cross-reference diagnostic, not an astronomical detection or completeness evaluation.

## Limitations

- Purposive selection; not representative and not suitable for population-level completeness estimates.
- Known TOI status is selection provenance only, not a label supplied to the audit.
- Maximum 25 selected TCE entries per target; truncation is reported.
- No candidate rows or full science products are downloaded.
- Current archive endpoint availability is not first-public-availability evidence.
- No planet confirmation, false-positive classification, mission calibration, or operational readiness is implied.
