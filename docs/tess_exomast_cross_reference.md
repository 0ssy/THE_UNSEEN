# TESS Exo.MAST archive cross-reference audit

## Purpose

Exo.MAST exposes a target-level TCE listing and TCE-specific metadata endpoint for TESS. This utility records whether an exact TIC / DV sector range / TCE number tuple is present in the current service and, when listed, retrieves the associated metadata response.

The audit does **not** infer a physical object, planet confirmation, candidate disposition, non-detection, or first public availability. TCE numbers are tied to their DV search context and can change across pipeline runs.

## Reproduction

```bash
unseen-audit-tess-exomast-reference \
  --tic-id 24265684 \
  --tce-number 1 \
  --sector s0001-s0001 \
  --output data/processed/uere/tess_exomast_cross_reference.json
```

The command first queries the target's current `/tces/` listing. It queries `/info/` only if the exact `sNNNN-sNNNN:TCE_N` entry is present. It preserves request URLs, UTC retrieval time, response SHA-256 values, returned target identifiers, and the metadata JSON. An unavailable endpoint is recorded as unavailable; it is never converted into a claim that the TCE is absent.

The integration workflow checks the public TIC 24265684 / Sector 1 / TCE 1 tuple and uploads only the metadata audit. Its status can be `listed_metadata_retrieved`, `exact_tce_not_listed`, or an explicit unavailable/unverified state.

## Interpretation

A successful exact listing plus returned TIC identity verifies only that Exo.MAST currently exposes that target/sector/TCE context. It does not prove that an older CSV file and an XML product from another pipeline run refer to the same event. Candidate-level correspondence still needs product-version and ephemeris semantics, and should be tested against independently cross-referenced archive products.

## API reference

The official [Exo.MAST getting-started documentation](https://exo.mast.stsci.edu/docs/getting_started.html) documents:
- the TESS `/tces/` endpoint, which lists TCE numbers together with sector ranges;
- the TESS `/info/` endpoint, which requires both a TCE number and sector range.

The API is queried read-only. If it is temporarily unavailable, the audit records that limitation and does not treat service failure as a non-detection.
