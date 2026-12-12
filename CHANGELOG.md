# Changelog

Changes are recorded for the working project. This file does not imply that a version has been publicly released.

## NASA/TESS readiness follow-up — 2026-12-12

- Added an evidence-backed TESS operational-readiness roadmap focused on an auditable evidence-completeness and provenance layer for human review alongside existing triage tools.
- Added `unseen-inventory-tess-tce`, a standard-library MAST archive inventory that records directory, HTTP, product-preamble, and column-schema metadata without saving candidate rows.
- Verified 134 current, 25 prior-version, and 2 replacement CSV listings; added regression coverage for complete directory-listing reads. The latest local suite passes 42 tests.
- The inventory is not a TCE adapter, classifier, or scientific benchmark. No NASA adoption or endorsement is claimed.

## Unreleased closeout work — 2026-12-08 to 2026-12-09

- Hardened UERE evidence validation, profile selection, provenance handling, scoped absence rules, and cross-mission comparison gates.
- Added Kepler and TESS SPOC archive adapters and a descriptive Kepler-10 product-pair assessment. The pair contains no detector-search comparison.
- Added IB1.0, a family-held-out synthetic benchmark with separate public evidence, hidden labels, partition indexes, and file hashes.
- Added majority-class, fixed-rule, and training-only Random Forest baselines with per-class metrics, probability metrics for the Random Forest, calibration bins, and selective-performance summaries.
- Added held-out IB1 follow-up recommendation scoring and deterministic quality-budget comparisons. Information gain remains unmodeled.
- Added regression tests, reproducibility instructions, architecture and methodology guides, and an expanded data dictionary.
- Applied the owner-approved MIT license to original project software and CC BY 4.0 to the four generated IB1.0 core files; documented exclusions and attribution. No changes have been copied to GitHub or publicly released.

## 0.1.0 — package metadata only

`0.1.0` is the version declared in `pyproject.toml`. It identifies package metadata and is not a public research release, scientific acceptance, or validation statement.
