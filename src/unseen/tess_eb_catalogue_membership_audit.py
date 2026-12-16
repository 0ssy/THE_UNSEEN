"""Audit TIC membership in the TESS-EBs v1.0 catalogue via the VizieR catalogue service.

A match is a catalogue-recorded eclipsing-binary signal. A non-match is only a
non-match in the retrieved v1.0 snapshot, whose published scope is TESS
2-minute light curves from Sectors 1-26. It is never a quiet-star label.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
from typing import Any

CATALOGUE_PAGE = "https://archive.stsci.edu/hlsp/tess-ebs"
VIZIER_TABLE_PAGE = "https://vizier.cfa.harvard.edu/viz-bin/VizieR-3?-source=J/ApJS/258/16"
CATALOGUE_DOI = "https://doi.org/10.17909/t9-9gm4-fx30"
VIZIER_CATALOGUE_ID = "J/ApJS/258/16/tess-ebs"
CATALOGUE_SCOPE = {
    "version": "v1.0",
    "sectors": [1, 26],
    "cadence": "2-minute TESS Light Curve Files",
    "approximate_catalogue_size_reported_by_mast": 4580,
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_tic(value: object) -> str:
    text = str(value or "").strip()
    match = re.fullmatch(r"(?:TIC\s*)?([0-9]{1,16})(?:\.0+)?", text, re.IGNORECASE)
    if not match:
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    return str(int(match.group(1)))


def _normalise_column(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "mask") and getattr(value, "mask", False):
        return None
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float) and value != value:
        return None
    return value


def _candidate_tic_column(fieldnames: list[str]) -> str:
    for candidate in ("tic_id", "TIC", "ticid", "ID", "tess_id"):
        for field in fieldnames:
            if _normalise_column(field) == _normalise_column(candidate):
                return field
    raise ValueError("Candidate frame has no recognized TIC identifier column.")


def _catalogue_tic_column(fieldnames: list[str]) -> str:
    for candidate in ("tess_id", "TIC", "ticid", "tic_id", "TIC ID"):
        for field in fieldnames:
            if _normalise_column(field) == _normalise_column(candidate):
                return field
    raise ValueError(
        "TESS-EBs VizieR table has no recognized tess_id/TIC identifier column."
    )


def read_candidate_tics(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Candidate frame is missing its CSV header.")
        key = _candidate_tic_column(reader.fieldnames)
        ids = [normalize_tic(row.get(key)) for row in reader]
    if not ids:
        raise ValueError("Candidate frame contains no TIC rows.")
    if len(ids) != len(set(ids)):
        raise ValueError("Candidate frame contains duplicate TIC identifiers.")
    return ids


def read_catalogue_rows(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    opener = gzip.open if path.suffix.casefold() == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as handle:
        lines = (line for line in handle if line.strip() and not line.lstrip().startswith("#"))
        reader = csv.DictReader(lines)
        if not reader.fieldnames:
            raise ValueError("TESS-EBs VizieR table is missing its CSV header.")
        key = _catalogue_tic_column(reader.fieldnames)
        rows = []
        for raw in reader:
            tic = normalize_tic(raw.get(key))
            rows.append({
                "tic_id": tic,
                "record": {str(k): _clean(v) for k, v in raw.items()},
            })
    return list(reader.fieldnames), rows


def build_membership_report(
    candidate_tics: list[str],
    catalogue_rows: list[dict[str, Any]],
    source_metadata: dict[str, Any],
    candidate_frame_sha256: str,
    catalogue_sha256: str,
    retrieved_at_utc: str,
) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in catalogue_rows:
        tic = normalize_tic(item.get("tic_id"))
        grouped.setdefault(tic, []).append(item["record"])

    targets = []
    for tic in candidate_tics:
        matches = grouped.get(tic, [])
        targets.append({
            "target_id": f"TIC {tic}",
            "membership_status": (
                "matched_in_tess_ebs_v1_0" if matches
                else "no_matching_entry_in_tess_ebs_v1_0"
            ),
            "matched_signal_count": len(matches),
            "matched_records": matches,
            "permitted_interpretation": (
                "The retrieved TESS-EBs v1.0 catalogue contains one or more EB signal records for this TIC. "
                "This is a known EB confounder flag; it does not by itself identify the source of any specific transit-like signal."
                if matches else
                "No row for this TIC was found in the retrieved TESS-EBs v1.0 snapshot. This does not establish that the target is not an eclipsing binary or is astrophysically quiet."
            ),
        })
    return {
        "schema_version": "1.0",
        "audit_status": "completed",
        "source": {
            **source_metadata,
            "catalogue_page": CATALOGUE_PAGE,
            "vizier_table_page": VIZIER_TABLE_PAGE,
            "primary_reference_doi": CATALOGUE_DOI,
            "catalogue_scope": CATALOGUE_SCOPE,
            "retrieved_at_utc": retrieved_at_utc,
            "catalogue_sha256": catalogue_sha256,
        },
        "candidate_frame_sha256": candidate_frame_sha256,
        "candidate_count": len(candidate_tics),
        "catalogue_row_count": len(catalogue_rows),
        "catalogue_unique_tic_count": len({row["tic_id"] for row in catalogue_rows}),
        "matched_candidate_count": sum(bool(x["matched_records"]) for x in targets),
        "unmatched_candidate_count": sum(not x["matched_records"] for x in targets),
        "targets": targets,
        "interpretation_limits": [
            "TESS-EBs v1.0 covers 2-minute TESS Light Curve Files from Sectors 1-26 only.",
            "The catalogue is not a complete eclipsing-binary census; non-membership is not evidence of no eclipsing binary.",
            "A TIC may have multiple signal_id records; all matching rows are retained.",
            "A catalogue EB match is a confounder flag, not proof that a particular TCE is caused by an eclipsing binary.",
            "This audit does not establish quiet-star status, absence of transits, or completeness of observations.",
            "The rows are retrieved from the VizieR mirror of the published catalogue; the exact catalogue identifier, returned columns, and response hash are recorded.",
        ],
    }


def fetch_vizier_catalogue(output_path: Path, vizier_factory=None) -> tuple[dict[str, Any], Path]:
    """Retrieve the complete published table, trying documented VizieR mirrors.

    CDS Strasbourg has reported degraded VizieR availability. The mirror order
    is explicit and recorded so a successful retrieval is reproducible.
    """
    if vizier_factory is None:
        from astroquery.vizier import Vizier
        vizier_factory = Vizier

    output_path.parent.mkdir(parents=True, exist_ok=True)
    mirrors = [
        "vizier.cfa.harvard.edu",
        "vizier.idia.ac.za",
        "vizier.nao.ac.jp",
    ]
    failures = []
    for mirror in mirrors:
        try:
            client = vizier_factory(
                columns=["**"],
                row_limit=-1,
                timeout=180,
                vizier_server=mirror,
            )
            tables = client.get_catalogs(VIZIER_CATALOGUE_ID)
            if not tables:
                failures.append({"mirror": mirror, "error": "No tables returned."})
                continue
            if len(tables) != 1:
                raise RuntimeError(
                    f"VizieR returned {len(tables)} tables for the requested single-table catalogue; refusing to choose implicitly."
                )
            table = tables[0]
            table.write(output_path, format="ascii.csv", overwrite=True)
            metadata = {
                "source_type": "VizieR catalogue service via Astroquery",
                "catalogue_id": VIZIER_CATALOGUE_ID,
                "retrieval_method": "astroquery.vizier.Vizier.get_catalogs",
                "vizier_server": mirror,
                "mirror_attempt_order": mirrors,
                "returned_table_count": len(tables),
                "returned_row_count": len(table),
                "returned_column_names": list(table.colnames),
                "downloaded_size_bytes": output_path.stat().st_size,
            }
            return metadata, output_path
        except Exception as exc:
            failures.append({
                "mirror": mirror,
                "error_type": type(exc).__name__,
                "error": str(exc),
            })
    raise RuntimeError(
        "All configured VizieR mirrors failed for "
        f"{VIZIER_CATALOGUE_ID!r}: {json.dumps(failures, sort_keys=True)}"
    )


def run_audit(
    candidate_frame: Path,
    output_dir: Path,
    catalogue_fetcher=None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    candidate_tics = read_candidate_tics(candidate_frame)
    fetcher = catalogue_fetcher or fetch_vizier_catalogue
    source_metadata, catalogue_path = fetcher(output_dir / "tess_ebs_v1_0_vizier.csv")
    header, catalogue_rows = read_catalogue_rows(catalogue_path)
    source_metadata["header_columns"] = header
    return build_membership_report(
        candidate_tics=candidate_tics,
        catalogue_rows=catalogue_rows,
        source_metadata=source_metadata,
        candidate_frame_sha256=sha256_file(candidate_frame),
        catalogue_sha256=sha256_file(catalogue_path),
        retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = run_audit(args.candidate_frame, args.output_dir)
    except Exception as exc:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        result = {
            "schema_version": "1.0",
            "audit_status": "source_query_or_download_failed",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "candidate_frame_sha256": sha256_file(args.candidate_frame),
            "catalogue_page": CATALOGUE_PAGE,
            "vizier_table_page": VIZIER_TABLE_PAGE,
            "primary_reference_doi": CATALOGUE_DOI,
            "catalogue_scope": CATALOGUE_SCOPE,
            "interpretation": "No EB membership result is available; no candidate is classified as EB-free or quiet.",
        }
        (args.output_dir / "tess_eb_membership_audit.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result, indent=2))
        raise SystemExit(1)
    output = args.output_dir / "tess_eb_membership_audit.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(output),
        "candidate_count": result["candidate_count"],
        "matched_candidate_count": result["matched_candidate_count"],
        "unmatched_candidate_count": result["unmatched_candidate_count"],
        "catalogue_sha256": result["source"]["catalogue_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
