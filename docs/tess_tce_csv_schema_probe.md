# TESS TCE CSV schema probe

## Purpose

This utility retrieves the official MAST TCE CSV field-description document and compares the header metadata of one current and one archived Sector 1 TCE statistics CSV. It reads only comment/preamble lines and the CSV header line. It does not consume or save candidate rows.

Run locally:

```bash
python -m unseen.probe_tess_tce_csv_schema --output-dir data/raw/tess_tce_schema_probe
```

The output directory is beneath ignored `data/raw/`. It contains the public field-description text and a JSON report with its URL, retrieval metadata, SHA-256, line count, and local path. The report records each product's URL, archive area, HTTP metadata, product preamble, ordered column names, header hash, and a current-versus-prior schema comparison.

## Reproducible remote probe

The `.github/workflows/tess-tce-schema-probe.yml` workflow runs the offline parser tests, retrieves the official MAST description and two exact Sector 1 product headers, and uploads a short-lived metadata-only artifact. The workflow must pass before any field mapping is treated as supported.

## Scientific and data boundary

The TCE CSV schema has changed across archive vintages. A column name is not a semantic mapping by itself. The next row-adapter step must cite the official field description, retain the exact source header and schema hash, validate units and sentinel handling, and reject unknown schema versions.

This probe intentionally does not read candidate rows, create UERE evidence cards, infer observation completeness, assign candidate dispositions, or establish first public availability. Product `Created Date`, HTTP `Last-Modified`, and retrieval time are diagnostics only. The selected two files are a schema comparison sample, not a representative archive cohort.

The official TESS Science Data Products Description Document describes the separate DV XML/FITS products; those definitions must not be silently reused as definitions for similarly named CSV fields. The row adapter must use the exact TCE CSV description and version-specific archive headers.

## Sources

- MAST TESS TCE bulk-download directory: https://archive.stsci.edu/missions/tess/catalogs/tce/
- MAST TCE CSV field descriptions: https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt
- TESS Science Data Products Description Document: https://archive.stsci.edu/files/live/sites/mast/files/home/missions-and-data/active-missions/tess/_documents/EXP-TESS-ARC-ICD-TM-0014-Rev-F.pdf

The 129-column current archive variant is accepted only for its unchanged 123 reviewed columns. Its six additional `tce_ditco_j*` columns remain raw and unmapped because the official description file is still dated 2021 and does not define them. The metadata-only probe records the exact header fingerprint and column additions before this partial mapping is enabled.
