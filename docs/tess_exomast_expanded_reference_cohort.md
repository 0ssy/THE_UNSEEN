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

## First live audit result

The expanded 11-target audit completed successfully in GitHub Actions run 49099766508 (artifact 16669769968):

- 11/11 target TCE listings were retrieved.
- 137 TCE metadata records were selected and retrieved; all 137 returned the requested TIC identity.
- 11 unique DVR XML products were resolved through MAST using the DVT observation IDs.
- 135 of 137 catalogue CSV HEAD checks were available across 34 unique URLs. Two returned HTTP 503 and remain unverified; neither is treated as unavailable or absent.
- 13 DVT filenames matched the exact requested TIC, search identifier, and sector range; 124 records referred to different search/sector contexts. There were zero target-identity mismatches.
- Two targets were truncated at the configured 25-entry cap: TIC 307210830 and TIC 150428135. Their selected TCE lists are not exhaustive.

The 13 exact file-context matches span seven TIC targets:

- TIC 24265684: TCE 1, sectors 1–1.
- TIC 346418409: TCE 1–4, sectors 14–86.
- TIC 257605131 / TOI-451: TCE 1, sectors 1–6.
- TIC 55650590 / TOI-206: TCE 1, sectors 1–65.
- TIC 259962054 / TOI-203: TCE 1, sectors 1–2.
- TIC 420112589 / TOI-1452: TCE 1–4, sectors 14–78.
- TIC 198212955 / TOI-1242: TCE 1, sectors 14–78.

This identifies five new independent targets with exact DVT file-context matches. These remain file-context matches only; each selected XML planet number and CSV/XML measurement comparison must still be audited before claiming a same-candidate product link.

A significant provenance result is that the Exo.MAST RESFILE field matched none of the 137 current MAST DVR XML product filenames. In some records RESFILE names a DVT FITS file; in others it references a different search timestamp. The audit therefore resolves the current DVR XML using the DVT observation ID and retains RESFILE only as raw provenance. A successful MAST resolution is not itself a same-candidate claim.

The two HTTP 503 responses were for the s0014-s0023 CSV URL listed for TIC 420112589 and TIC 198212955. The exact s0014-s0078 CSV URLs for both targets returned successful HEAD responses. The 503 responses are unverified, not evidence of missing data.

The durable derived summary is [`results/real_data/tess_exomast_expanded_reference_cohort_summary.json`](../results/real_data/tess_exomast_expanded_reference_cohort_summary.json). It preserves per-target counts, all 13 exact file-context matches, the two unverified HEAD results, and interpretation limits without committing candidate rows or science product bodies.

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

## Limitations

- Purposive selection; not representative and not suitable for population-level completeness estimates.
- Known TOI status is selection provenance only, not a label supplied to the audit.
- Maximum 25 selected TCE entries per target; truncation is reported.
- No candidate rows or full science products are downloaded.
- Current archive endpoint availability is not first-public-availability evidence.
- No planet confirmation, false-positive classification, mission calibration, or operational readiness is implied.
