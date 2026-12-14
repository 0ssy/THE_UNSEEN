# ExoFOP-TESS source snapshot and reference-candidate pool

## Purpose

This utility downloads the published ExoFOP-TESS TOI and community-candidate
(CTOI) CSV snapshots, preserves the exact source bytes, hashes each snapshot,
and creates a TIC-level inventory. It provides an auditable starting point for
selecting documented reference cases under
`docs/tess_negative_control_cohort_protocol.md`.

Official ExoFOP documentation describes the prebuilt CSV downloads:
- TOI: `https://exofop.ipac.caltech.edu/tess/json/tois.csv`
- CTOI: `https://exofop.ipac.caltech.edu/tess/json/ctois.csv`

The ExoFOP download-function documentation describes the TOI table's
disposition and sector fields and the prebuilt download files. The TESS
Exoplanet Vetter documentation describes the disposition codes FP, FA, APC,
PC, CP, and KP. Their mapping in the inventory is retained as source metadata,
not independently adjudicated truth.

## Run

```bash
python -m unseen.tess_exofop_reference_snapshot \
  --output-dir data/source_snapshots/exofop_tess_2026_12_14 \
  --timeout 30
```

The output directory contains both raw CSV snapshots and
`exofop_tess_reference_pool.json`. The JSON records retrieval timestamps,
HTTP metadata, byte counts, SHA-256 hashes, parsed row counts, and target-level
TOI/CTOI membership and reported dispositions.

## Scientific and selection limits

- This utility inventories the full source tables; it does not select the final
  cohort, match targets on detector outcomes, or download light curves.
- ExoFOP table membership and dispositions are time- and version-dependent.
- FP/FA/PC/APC/CP/KP are preserved as catalogue dispositions. They are not
  independent expert adjudications.
- The TOI and CTOI tables do not exhaust the TESS TCE catalogue or all known
  astrophysical variability. A catalogue-quiet target must be checked against
  every catalogue named in the frozen protocol, not merely these two tables.
- Absence from either table is not an astrophysical absence or a negative label.
- Sector values are preserved verbatim; product-level sector/cadence/quality
  verification through MAST remains a separate gate.
- This utility does not establish first-public availability; it records the
  time and metadata of the snapshot retrieval.

A human reviewer must select targets independently of THE_UNSEEN scores, freeze
the resulting manifest, review every source and disposition, and only then
retrieve and evaluate products.

## Source documentation

- [ExoFOP-TESS help and download functions](https://exofop.ipac.caltech.edu/tess/help.php) describes the TOI/CTOI tables and downloadable CSV snapshots.
- [NASA Exoplanet Archive TOI table column definitions](https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html) documents the TOI catalogue fields and disposition vocabulary.

For CTOI rows, the inventory preserves both the host TIC identifier and any
separate Candidate TIC ID / Candidate Name fields. These identifiers are not
silently substituted for one another when grouping by host target.
