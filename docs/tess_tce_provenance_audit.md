# TESS TCE schema registry and point-in-time availability audit

## Scope

The metadata-only archive inventory records file locations, preamble metadata, HTTP metadata, and CSV column headers. This tool builds a versioned registry of the distinct observed column layouts and flags cases where the same filename appears with different schema hashes. It does not read candidate rows and does not assign scientific meaning or units to fields.

The TESS archive documentation describes TCE products as threshold-crossing events with signal statistics and supporting data-validation products. TCEs are not vetted planet confirmations. The archive provides TCE CSV statistics and separate DV reports, summary PDFs, and time-series products. See the [MAST TESS data-product overview](https://outerspace.stsci.edu/spaces/TESS/pages/14563420/2.0+-+Data+Product+Overview) and [TCE bulk download page](https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_tce.html). The [TESS Science Data Products Description Document](https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf) documents the Data Validation product fields, but those XML fields must not be assumed to be identical to the CSV header fields.

## Run

First create the metadata-only archive inventory:

```bash
python -m unseen.tess_tce_archive_inventory --output data/raw/tess_tce_archive_inventory/archive_inventory.json
```

Build the schema registry and conservative availability audit for a declared decision time:

```bash
python -m unseen.tess_tce_provenance_audit \
  --inventory data/raw/tess_tce_archive_inventory/archive_inventory.json \
  --decision-time 2021-05-13T00:00:00Z \
  --output data/raw/tess_tce_provenance_audit/audit.json
```

By default, all files remain under ignored `data/raw/` storage. Do not commit archive candidate rows or private derived data.

## Availability policy

A file is eligible for a time-aware benchmark only when an explicit `first_publicly_available_at` timestamp is supported by a source URL and source description in an availability ledger. The ledger is a JSON object with a `records` array, or a JSON array. Each record must contain:

- `url`: exact archive product URL
- `first_publicly_available_at`: timezone-aware ISO-8601 timestamp
- `evidence_source`: short description of the evidence
- `source_url`: HTTPS URL to the release note, delivery record, DOI, or other supporting source

Pass it with `--availability-ledger path/to/availability_ledger.json`.

The tool deliberately does **not** infer first availability from:
- a product header `Created Date`
- HTTP `Last-Modified`
- filename timestamps
- the fact that a file is present in the current archive directory
- the time at which the inventory was run

These fields are preserved as diagnostics. Without explicit availability evidence, the status is `availability_unproven`, and the case must be excluded from the primary point-in-time cohort or handled in a separately reported exploratory cohort. Conflicting timestamps are marked `conflicting_availability_evidence`.

## Schema registry semantics

Each distinct ordered column layout receives a local schema identifier based on a canonical hash of the parsed column list. The inventory's raw `columns_sha256` values are retained separately because harmless header whitespace can change a raw-line hash without changing the parsed schema. If one filename occurs with more than one canonical column-layout hash, the output flags a schema change. Neither hash proves a pipeline version. No semantic aliasing is performed until each mapping is checked against a source-controlled schema description and representative archive products.

## Acceptance boundary

This implements metadata/schema inventory and a strict point-in-time evidence policy. It does not yet implement a TCE row adapter, a TCE evidence-completeness card, outcome labels, or a benchmark. Those steps require reviewed field semantics, units, per-product-version mappings, a validated availability ledger, and domain review.
