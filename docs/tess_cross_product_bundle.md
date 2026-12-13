# TESS cross-product evidence bundle

## Purpose

The CSV and DV XML adapters ingest different TESS SPOC products. This utility packages their independently generated evidence cards into one **target-level evidence bundle** when both identify the exact same TIC target.

It is not a same-candidate resolver. The TCE identifier and DV planet number are product- and pipeline-context identifiers; a shared TIC does not prove that the two rows describe the same astrophysical signal.

## Reproduction

First generate each card with its own adapter. Then run:

```bash
unseen-build-tess-cross-product-bundle \
  --csv-card data/processed/uere/tess_tce_csv_evidence_card.json \
  --xml-card data/processed/uere/tess_dvr_evidence_card.json \
  --output data/processed/uere/tess_cross_product_evidence_bundle.json
```

The command rejects malformed cards, non-TESS/non-SPOC inputs, cards that do not describe upstream TCE detections, cards claiming independent validation, non-JSON-safe values, and mismatched TIC identifiers.

## Output contract

- Both complete input cards are retained without field-level merging.
- CSV and XML investigation identifiers remain separate.
- Source hashes, schema/product metadata, assessments, and unknown observation metrics remain unchanged.
- `target_identity_agrees` means only that both products name the same TIC.
- `candidate_correspondence` is always `not_established` in this version.
- No period/epoch proximity is treated as proof of identity.
- No product timestamp or retrieval time is promoted to first-public-availability evidence.

## Why candidate matching is deferred

The CSV mapping is based on the current 123-column schema and its mapped period/epoch values come from the converged DV all-transits fit. The XML adapter preserves the TPS ephemeris and a separate fitted model. Their timestamps and fit semantics are not interchangeable by assumption. A defensible resolver needs version-aware time-system documentation, a validated ephemeris matching method, explicit handling of multiple TCEs and pipeline reruns, and tests against independently cross-referenced archive products.

Until those gates are met, the bundle is useful as a provenance-preserving investigator package, not a candidate identity claim.
