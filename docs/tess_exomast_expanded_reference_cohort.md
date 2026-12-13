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

## Limitations

- Purposive selection; not representative and not suitable for population-level completeness estimates.
- Known TOI status is selection provenance only, not a label supplied to the audit.
- Maximum 25 selected TCE entries per target; truncation is reported.
- No candidate rows or full science products are downloaded.
- Current archive endpoint availability is not first-public-availability evidence.
- No planet confirmation, false-positive classification, mission calibration, or operational readiness is implied.
