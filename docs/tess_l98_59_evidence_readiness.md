# L 98-59 TESS evidence-readiness gate

## Purpose

This gate joins three frozen evidence layers for the eight-target L 98-59
matched-parameter candidate pool: source-catalogue adjudication (ExoFOP,
NASA Exoplanet Archive, TESS-EBs and AAVSO VSX); public SPOC 120-second
product-integrity audit; Exo.MAST TCE listing scope restricted to sectors
represented by verified public SPOC products; and the frozen exact-context
TCE CSV/DV XML linkage summary.

The report is a readiness and provenance report, not a scientific label
generator. It prevents a catalogue non-match or archive product from being
mistaken for a quiet-star control.

## Fail-closed checks

The builder requires the candidate-frame SHA-256 to match all three upstream
records exactly. It requires identical TIC sets across the frame and audits,
a completed SPOC audit with every target verified and no unavailable, failed,
incomplete or truncated inventories, and exact equality between each target's
verified SPOC sector set and Exo.MAST cohort sector set.

Targets with catalogue review flags are retained but marked
catalogue_review_required. Other targets are marked
candidate_for_independent_review. Neither state is an astrophysical label.

## Interpretation

The exact-context linkage summary records seven identity-verified archive
record pairs, all retaining strict measurement-conflict status: six are
descriptively precision-limited and one has a material or unresolved mismatch.
A further 101 records with different DVT filename contexts were skipped.
Strictly supported same-search candidate links remain zero. These are archive
record comparisons, not independent astronomical detections.

The report records zero quiet-star controls admitted, zero positive-detection
labels admitted, independent review incomplete, and detector evaluation not
authorized. Those values remain until independent scientific review and a
predeclared detector protocol are complete. A target with no catalogue match
remains a candidate for review, not a quiet star.

## Reproduction

\`\`\`bash
PYTHONPATH=src python -m unseen.tess_l98_59_evidence_readiness \\
  --candidate-frame data/manifests/tess_l98_59_expanded_candidate_frame_2026-12-16.csv \\
  --source-adjudication results/real_data/tess_l98_59_expanded_candidate_source_adjudication_2026-12-16.json \\
  --spoc-audit results/real_data/tess_l98_59_expanded_spoc_product_availability_2026-12-16.json \\
  --exomast-cohort data/manifests/tess_l98_59_expanded_exomast_tce_cohort_2026-12-16.json \\
  --output results/real_data/tess_l98_59_evidence_readiness_v1.json
\`\`\`

The GitHub Actions workflow runs regression tests and builds an artifact from
the frozen evidence. No detector/UERE output is read or used for selection.
