# TESS frozen cohort manifest validator

The preregistered comparison-cohort protocol requires target-level selection
provenance, frozen catalogue snapshots, source references, and explicit label
scope. This validator makes those requirements executable before any target is
downloaded or scored.

## Run

```bash
python -m unseen.tess_cohort_manifest --manifest path/to/frozen_cohort.json
```

Or, after installing the project:

```bash
unseen-validate-tess-cohort --manifest path/to/frozen_cohort.json \
  --output results/real_data/tess_cohort_manifest_validation.json
```

The command exits non-zero when structural or provenance requirements fail.
The report includes a SHA-256 digest of the exact parsed manifest.

## Required target-level fields

Each target must declare a TIC identifier, one preregistered stratum, rationale,
selector, selection timestamp, sectors, source references, searched catalogue
snapshots (including release/vintage, query description, query timestamp and
snapshot SHA-256), matched catalogue identifiers, disposition status, and
label scope.

Catalogue-quiet targets are only quiet relative to the named frozen catalogues.
They must have no matched catalogue identifiers and use the exact
`catalogue_quiet_only` label scope. The validator rejects an astrophysical
absence label for this stratum. Explicit false-positive/nonplanetary records
must cite a disposition source and a source catalogue identifier.

## Limits

This is a structural and provenance gate, not an astronomical classifier. It
does not select targets, verify that a cited URL is true, retrieve archive
products, establish a physical absence, or certify that a source disposition
is correct. Human review and product-level validation remain mandatory.
