# TESS catalogue membership audit

## Purpose

`unseen.audit_tess_catalogue_membership` audits a separately prepared candidate
sampling frame against exact, locally frozen ExoFOP-TESS TOI and CTOI CSV
snapshots. It records exact TIC membership, source row references, input
SHA-256 hashes, and the permitted interpretation of a missing match.

It is deliberately **not** a target selector, an astrophysical labeler, or a
negative-control certification tool. Candidate sampling must be independent
of THE UNSEEN scores and detector outputs.

## Inputs

The candidate frame is a CSV with one row per unique TIC and a TIC identifier
column named one of `tic`, `tic_id`, `tic id`, `ticid`, `target_id`, or
`targetid`. Include `selection_rationale` and `selection_source_url` columns
to preserve why the sampling frame was assembled. These columns are retained
in the report; the tool does not independently verify the source.

The other inputs are the raw TOI and CTOI snapshots downloaded by
`unseen.tess_exofop_reference_snapshot`. Do not edit or re-export those files
before the audit; the hashes must describe the exact bytes used.

## Reproduction

```bash
python -m unseen.tess_exofop_reference_snapshot --output-dir data/raw/exofop-snapshot

python -m unseen.audit_tess_catalogue_membership \
  --candidate-frame data/manifests/tess_candidate_sampling_frame.csv \
  --toi-snapshot data/raw/exofop-snapshot/exofop_toi_snapshot.csv \
  --ctoi-snapshot data/raw/exofop-snapshot/exofop_ctoi_snapshot.csv \
  --output data/processed/tess_catalogue_membership_audit.json
```

The sampling-frame path above is an input contract, not a checked-in selected
cohort. A researcher must create and document that frame independently before
running the audit. No targets are preselected by this implementation.

## Interpretation

The report distinguishes membership in both snapshots, TOI only, CTOI only,
and no matching TIC row in the two supplied snapshots. The last state means
only that no row matched in those exact files. It does not mean that the target
has no TCE, no known planet, no astrophysical signal, or no variability.

A candidate cannot enter the final quiet-comparison stratum from this audit
alone. The broader protocol still requires additional versioned catalogue
checks (including the relevant TCE/known-planet sources), exact cross-match
review, independent selection review, and archive-product eligibility checks.
Unavailable products and missing catalogue entries remain distinct states.

## Safety gates

- Duplicate TICs in the candidate frame are rejected.
- TIC identifiers are exact string keys; leading zeroes are preserved.
- Both catalogue snapshots and the candidate frame are SHA-256 hashed.
- Raw catalogue rows and source row numbers are retained for every match.
- The tool never emits an astrophysical negative label.
- This audit does not retrieve MAST light curves, verify sectors, validate
  FITS headers, preprocess data, or run detectors.
