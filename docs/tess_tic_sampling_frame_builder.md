# Reproducible TESS TIC sampling-frame builder

## Purpose

`unseen.build_tess_tic_sampling_frame` executes a researcher-authored, predeclared
TESS Input Catalog (TIC) query against the official MAST filtered TIC service.
It runs the recommended count query first, refuses results above the declared
maximum, then retrieves rows through the dedicated `.Rows` service. The output
is a sampling frame for subsequent independent catalogue and archive checks,
not a selected quiet-star cohort.

The MAST service documentation recommends the count endpoint before row
retrieval and identifies `Mast.Catalogs.Filtered.Tic.Rows` as the data-only
endpoint. See the [MAST service reference](https://mast.stsci.edu/api/v0/_services.html)
and [MAST Python examples](https://masttest.stsci.edu/api/v0/pyex.html).

## Query-plan contract

Create a JSON plan before looking at THE UNSEEN detector outputs. It must include:

- a unique `plan_id`;
- an ISO-8601 `predeclared_at_utc` timestamp;
- a scientific `selection_rationale` and explicit `selection_protocol`;
- a list of TIC columns including `ID`;
- explicit MAST filter objects (`paramName` and `values`);
- a hard `max_results` cap.

Example shape (the values below are an example query, not a recommended final
scientific cohort definition):

```json
{
  "schema_version": "1.0",
  "plan_id": "TESS-EXAMPLE-v1",
  "predeclared_at_utc": "2026-12-15T08:00:00Z",
  "selection_rationale": "Example stellar-parameter stratum for a pilot.",
  "selection_protocol": "Freeze the query before examining detector outputs.",
  "columns": ["ID", "ra", "dec", "Tmag", "Teff", "logg", "rad"],
  "filters": [
    {"paramName": "Teff", "values": [{"min": 3000, "max": 4500}]},
    {"paramName": "logg", "values": [{"min": 4.0, "max": 5.2}]},
    {"paramName": "Tmag", "values": [{"min": 8, "max": 14}]}
  ],
  "max_results": 100
}
```

## Run

Install the project and dependencies, then run:

```bash
unseen-build-tess-tic-query-plan-frame \
  --query-plan data/manifests/tess_tic_sampling_query_plan.json \
  --output-dir data/raw/tess_tic_sampling_frame/v1
```

The builder records the exact count and rows service names, columns, filters,
query-plan digest, returned-row digest, CSV digest, query timestamp, and counts.
It writes a CSV suitable for the ExoFOP membership audit, a JSON copy of the
returned rows, and a provenance manifest.

## Fail-closed behavior

- If the count exceeds `max_results`, no rows request is made.
- If count and rows-service results disagree, the build fails rather than
  freezing a potentially truncated result.
- Duplicate or malformed TIC identifiers are rejected.
- The query plan must include explicit filters and an identifier column.
- No query result is silently sampled or truncated.

## Scientific limits

TIC parameters are catalogue metadata, not independently measured truth.
This builder does not establish a quiet star, non-detection, target eligibility,
TOI/CTOI/TCE absence, sector coverage, or public SPOC product availability.
A missing catalogue row is not a physical absence. The resulting frame must
still pass source-scoped catalogue checks, independent selection review, and
MAST product verification before it can enter a frozen validation cohort.


## Reproducibility safeguards

The builder refuses to overwrite a non-empty output directory, rejects a future or timezone-naive predeclaration timestamp, and records that the timestamp is self-reported. This makes the claimed chronology auditable but does not independently prove when the researcher created or froze the plan; retain the original version-control commit or external timestamped record as supporting evidence.
