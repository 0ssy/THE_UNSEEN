"""Build a reproducible, explicitly specified TIC sampling frame from MAST.

The query plan is researcher-authored and frozen before detector evaluation.
This command retrieves catalogue metadata only; it does not certify quiet stars,
select astrophysical truth, or establish TESS observing-product availability.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Callable

SERVICE_COUNT = "Mast.Catalogs.Filtered.Tic"
SERVICE_ROWS = "Mast.Catalogs.Filtered.Tic.Rows"
MAST_API_URL = "https://mast.stsci.edu/api/v0/"
BUILDER_VERSION = "tess-tic-sampling-frame-builder-0.1.0"
MAX_SAFE_QUERY_ROWS = 500_000


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _json_value(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "mask") and getattr(value, "mask", False):
        return None
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _table_columns(table: Any) -> list[str]:
    columns = getattr(table, "colnames", None)
    if columns is not None:
        return [str(column) for column in columns]
    if isinstance(table, list) and table and isinstance(table[0], dict):
        return list(table[0])
    raise ValueError("MAST returned a table without identifiable columns.")


def _table_records(table: Any) -> list[dict[str, Any]]:
    columns = _table_columns(table)
    records = []
    for row in table:
        records.append({column: _json_value(row[column]) for column in columns})
    return records


def _extract_count(table: Any) -> int:
    records = _table_records(table)
    if len(records) != 1 or len(records[0]) != 1:
        raise ValueError("MAST count query did not return exactly one scalar value.")
    value = next(iter(records[0].values()))
    try:
        count = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"MAST returned an invalid TIC count: {value!r}") from exc
    if count < 0:
        raise ValueError("MAST returned a negative TIC count.")
    return count


def validate_query_plan(plan: Any) -> list[str]:
    errors = []
    if not isinstance(plan, dict):
        return ["Query plan must be a JSON object."]
    if plan.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'.")
    for field in ("plan_id", "selection_rationale", "selection_protocol", "predeclared_at_utc"):
        if not isinstance(plan.get(field), str) or not plan[field].strip():
            errors.append(f"{field} must be a non-empty string.")
    columns = plan.get("columns")
    if not isinstance(columns, list) or not columns or not all(
        isinstance(item, str) and item.strip() for item in columns
    ):
        errors.append("columns must be a non-empty list of column names.")
    elif not any(item.strip().casefold() in {"id", "tic", "ticid"} for item in columns):
        errors.append("columns must include the TIC identifier column ID.")
    filters = plan.get("filters")
    if not isinstance(filters, list) or not filters:
        errors.append("filters must be a non-empty list of explicit MAST filter objects.")
    else:
        for index, item in enumerate(filters):
            if not isinstance(item, dict):
                errors.append(f"filters[{index}] must be an object.")
                continue
            if not isinstance(item.get("paramName"), str) or not item["paramName"].strip():
                errors.append(f"filters[{index}].paramName must be a non-empty string.")
            if not isinstance(item.get("values"), list) or not item["values"]:
                errors.append(f"filters[{index}].values must be a non-empty list.")
    max_results = plan.get("max_results")
    if isinstance(max_results, bool) or not isinstance(max_results, int) or max_results < 1:
        errors.append("max_results must be a positive integer.")
    elif max_results > MAX_SAFE_QUERY_ROWS:
        errors.append(f"max_results cannot exceed {MAX_SAFE_QUERY_ROWS}.")
    if errors:
        return errors
    try:
        declared_at = datetime.fromisoformat(plan["predeclared_at_utc"].replace("Z", "+00:00"))
        if declared_at.tzinfo is None or declared_at.utcoffset() is None:
            errors.append("predeclared_at_utc must include an explicit UTC offset.")
        elif declared_at.astimezone(timezone.utc) > datetime.now(timezone.utc):
            errors.append("predeclared_at_utc cannot be in the future.")
    except ValueError:
        errors.append("predeclared_at_utc must be an ISO-8601 timestamp.")
    return errors


def build_sampling_frame(
    plan: dict,
    output_dir: Path,
    *,
    service_request: Callable[[str, dict], Any] | None = None,
) -> dict:
    errors = validate_query_plan(plan)
    if errors:
        raise ValueError("Invalid TIC query plan: " + "; ".join(errors))

    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. Use a new directory for each frozen query."
        )

    if service_request is None:
        from astroquery.mast import Mast
        service_request = Mast.service_request

    columns = ",".join(plan["columns"])
    filters = plan["filters"]
    count_params = {"columns": "COUNT_BIG(*)", "filters": filters}
    count_table = service_request(SERVICE_COUNT, count_params)
    matched_count = _extract_count(count_table)
    if matched_count > plan["max_results"]:
        raise ValueError(
            f"MAST query matched {matched_count} TIC rows, exceeding the predeclared "
            f"max_results={plan['max_results']}. Narrow the frozen query plan; no rows downloaded."
        )
    if matched_count == 0:
        raise ValueError("MAST query returned zero TIC rows; no sampling frame was written.")

    rows_params = {"columns": columns, "filters": filters}
    rows_table = service_request(SERVICE_ROWS, rows_params)
    records = _table_records(rows_table)
    if len(records) != matched_count:
        raise ValueError(
            f"MAST count query returned {matched_count} rows but the rows service returned "
            f"{len(records)}. Refusing to freeze a potentially truncated sampling frame."
        )

    tic_column = next(
        (name for name in records[0] if name.casefold() in {"id", "tic", "ticid"}),
        None,
    )
    if tic_column is None:
        raise ValueError("MAST rows response does not contain the requested TIC identifier column.")
    seen = set()
    frame_rows = []
    for index, record in enumerate(records, start=1):
        raw_tic = record.get(tic_column)
        if raw_tic is None or not str(raw_tic).strip().isdigit():
            raise ValueError(f"MAST row {index} has an invalid TIC identifier: {raw_tic!r}")
        tic = str(raw_tic).strip()
        if tic in seen:
            raise ValueError(f"MAST returned duplicate TIC identifier {tic}.")
        seen.add(tic)
        frame_rows.append({
            **record,
            "tic_id": tic,
            "target_id": f"TIC {tic}",
            "selection_rationale": plan["selection_rationale"],
            "selection_source_url": MAST_API_URL,
        })

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "tess_tic_sampling_frame.csv"
    json_path = output_dir / "tess_tic_sampling_frame_rows.json"
    manifest_path = output_dir / "tess_tic_sampling_frame_manifest.json"

    fieldnames = list(frame_rows[0])
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(frame_rows)

    rows_payload = (json.dumps(frame_rows, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    json_path.write_bytes(rows_payload)
    csv_bytes = csv_path.read_bytes()
    plan_payload = (json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    queried_at = datetime.now(timezone.utc).isoformat()
    manifest = {
        "schema_version": "1.0",
        "builder_version": BUILDER_VERSION,
        "plan_id": plan["plan_id"],
        "queried_at_utc": queried_at,
        "predeclared_at_utc": plan["predeclared_at_utc"],
        "predeclaration_timestamp_is_self_reported": True,
        "mast_service": {"count": SERVICE_COUNT, "rows": SERVICE_ROWS, "api_url": MAST_API_URL},
        "query": {"columns": columns, "filters": filters},
        "selection_rationale": plan["selection_rationale"],
        "selection_protocol": plan["selection_protocol"],
        "max_results": plan["max_results"],
        "matched_count": matched_count,
        "returned_row_count": len(frame_rows),
        "unique_tic_count": len(seen),
        "query_plan_sha256": _sha256_bytes(plan_payload),
        "rows_json_sha256": _sha256_bytes(rows_payload),
        "sampling_frame_csv_sha256": _sha256_bytes(csv_bytes),
        "files": {
            "sampling_frame_csv": csv_path.name,
            "rows_json": json_path.name,
        },
        "interpretation_limits": [
            "This is a TIC catalogue sampling frame, not a scientifically adjudicated quiet-star cohort.",
            "TIC stellar parameters and catalogue membership are source-reported metadata and may be uncertain or revised.",
            "The query does not establish TESS observation coverage or public SPOC product availability.",
            "No absence of a TOI, CTOI, TCE, planet, or astrophysical signal is inferred.",
            "The exact query plan, count, returned rows, and output hashes must be retained with any downstream cohort manifest.",
            "The plan must be frozen before detector/UERE outputs are inspected to avoid outcome-dependent selection.",
        ],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-plan", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.query_plan.read_text(encoding="utf-8"))
    manifest = build_sampling_frame(plan, args.output_dir)
    print(json.dumps({
        "plan_id": manifest["plan_id"],
        "matched_count": manifest["matched_count"],
        "sampling_frame_csv_sha256": manifest["sampling_frame_csv_sha256"],
        "manifest": str(args.output_dir / "tess_tic_sampling_frame_manifest.json"),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
