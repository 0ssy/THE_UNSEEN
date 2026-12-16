# Expanded L 98-59 Exo.MAST TCE archive audit

This audit queries Exo.MAST for the eight TICs in the frozen 10-degree matched-parameter candidate pool. For each target, the query scope is limited to sectors for which the completed public SPOC product audit verified 120-second products.

The exact TIC list, sector sets, candidate-frame digest, and SPOC target-manifest digest are pinned in `data/manifests/tess_l98_59_expanded_exomast_tce_cohort_2026-12-16.json`. The validator refuses a candidate-frame, target-manifest, target-set, or sector-set mismatch before any Exo.MAST request is made.

The workflow `.github/workflows/tess-l98-59-expanded-exomast-tce-audit.yml` reuses the existing metadata-only `unseen.tess_exomast_reference_cohort` auditor. It queries each TIC's Exo.MAST TCE listing, selects entries whose sector ranges overlap the verified SPOC sector set, requests per-TCE metadata, checks returned target identity, checks DVT filename context, resolves DVR XML product references from the current MAST product manifest, and sends metadata-only HEAD requests to exact TCE statistics CSV endpoints. It does not download TCE candidate rows or DV XML payloads.

Interpretation constraints:
- `no_tce_listed_for_selected_sectors` means no listing entry was returned for the selected sector scope at query time. It is not an astrophysical non-detection or quiet-star label.
- A TCE is an upstream pipeline detection, not a confirmed planet.
- A DVT filename context match verifies TIC/search/sector context only; it does not prove the TCE planet number. XML-level planet-number checks and exact CSV/XML measurement linkage remain separate gates.
- DVR XML manifest resolution and CSV HEAD availability are archive metadata states, not proof that candidate products agree.
- Targets with unavailable or invalid listing responses remain unverified, not negative.

The candidate pool remains purposive. No target is classified as a validated quiet-star control by this audit.
