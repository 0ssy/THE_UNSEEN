"""Build a provenance-preserving TIC sampling frame from researcher-defined MAST filters.

The command deliberately requires an explicit filter specification and selection
rationale. It inventories TIC rows; it does not classify astrophysical outcomes,
select a quiet-star control group, or run THE UNSEEN detectors.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
import sys
from urllib.request import Request, urlopen

MAST_INVOKE_URL = "https://mast.stsci.edu/api/v0/invoke"
USER_AGENT = f"python-requests/{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
TIC_ID_KEYS = {"id", "ticid", "tic_id", "tic"}


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _normalise_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _find_tic_value(row: dict) -> str:
    for key, value in row.items():
        if _normalise_key(key) in {_normalise_key(x) for x in TIC_ID_KEYS}:
            text = str(value).strip()
            if re.fullmatch(r"[0-9]{1,16}", text):
                return text
            raise ValueError(f"MAST returned an invalid TIC identifier in {key!r}: {value!r}")
    raise ValueError("MAST row did not contain a recognized TIC ID/ID column.")


def _extract_count(response: dict) -> int:
    if not isinstance(response, dict) or response.get("status") == "ERROR":
        raise RuntimeError(f"MAST count query failed: {response!r}")
    data = response.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise ValueError(f"MAST count response has no count row: {response!r}")
    for key, value in data[0].items():
        normalized = _normalise_key(key)
        if normalized in {"countbig", "count", "countbigstar", "bigcounts"}:
            count = int(value)
            if count < 0:
                raise ValueError("MAST returned a negative row count.")
            return count
    # The filtered TIC count service returns its aggregate under Column1.
    if len(data[0]) == 1 and _normalise_key(next(iter(data[0]))) == "column1":
        try:
            count = int(next(iter(data[0].values())))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"MAST count value is not an integer: {data[0]!r}") from exc
        if count < 0:
            raise ValueError("MAST returned a negative row count.")
        return count
    raise ValueError(f"Could not identify COUNT_BIG(*) in MAST response: {data[0]!r}")


def _extract_rows(response: dict) -> list[dict]:
    if not isinstance(response, dict) or response.get("status") == "ERROR":
        raise RuntimeError(f"MAST TIC rows query failed: {response!r}")
    rows = response.get("data")
    if not isinstance(rows, list):
        raise ValueError(f"MAST TIC rows response has no data array: {response!r}")
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("MAST TIC rows response contains a non-object row.")
    return rows


def validate_position(position: object | None) -> dict | None:
    if position is None:
        return None
    if not isinstance(position, dict) or not {"ra", "dec", "radius"}.issubset(position):
        raise ValueError("Position search requires ra, dec, and radius.")
    try:
        ra, dec, radius = (float(position[key]) for key in ("ra", "dec", "radius"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Position ra, dec, and radius must be numeric.") from exc
    if not 0.0 <= ra < 360.0:
        raise ValueError("Position ra must be in [0, 360) degrees.")
    if not -90.0 <= dec <= 90.0:
        raise ValueError("Position dec must be in [-90, 90] degrees.")
    if not 0.0 < radius <= 180.0:
        raise ValueError("Position radius must be in (0, 180] degrees.")
    return {"ra": ra, "dec": dec, "radius": radius}


def position_bbox_filters(position: dict) -> list[dict]:
    """Return conservative RA/Dec bounds for a spherical cone search."""
    dec = math.radians(position["dec"])
    radius = math.radians(position["radius"])
    dec_min = max(-90.0, position["dec"] - position["radius"])
    dec_max = min(90.0, position["dec"] + position["radius"])
    if position["radius"] >= 90.0 or abs(position["dec"]) + position["radius"] >= 90.0:
        ra_values = [{"min": 0.0, "max": 360.0}]
    else:
        half_width = math.degrees(math.asin(
            min(1.0, math.sin(radius) / math.cos(dec))
        ))
        ra_min = (position["ra"] - half_width) % 360.0
        ra_max = (position["ra"] + half_width) % 360.0
        if ra_min <= ra_max and position["ra"] - half_width >= 0 and position["ra"] + half_width < 360:
            ra_values = [{"min": ra_min, "max": ra_max}]
        else:
            ra_values = [
                {"min": 0.0, "max": ra_max},
                {"min": ra_min, "max": 360.0},
            ]
    return [
        {"paramName": "ra", "values": ra_values},
        {"paramName": "dec", "values": [{"min": dec_min, "max": dec_max}]},
    ]


def angular_separation_degrees(ra_a: float, dec_a: float, ra_b: float, dec_b: float) -> float:
    ra_a, dec_a, ra_b, dec_b = map(math.radians, (ra_a, dec_a, ra_b, dec_b))
    delta_ra = ra_b - ra_a
    delta_dec = dec_b - dec_a
    haversine = (
        math.sin(delta_dec / 2.0) ** 2
        + math.cos(dec_a) * math.cos(dec_b) * math.sin(delta_ra / 2.0) ** 2
    )
    return math.degrees(2.0 * math.asin(math.sqrt(min(1.0, haversine))))


def _row_coordinate(row: dict, key: str) -> float:
    for name, value in row.items():
        if str(name).casefold() == key.casefold():
            try:
                coordinate = float(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"MAST row has invalid {key} coordinate: {value!r}") from exc
            if not math.isfinite(coordinate):
                raise ValueError(f"MAST row has non-finite {key} coordinate.")
            return coordinate
    raise ValueError(f"MAST row is missing required {key} coordinate for cone filtering.")


def build_request(
    service: str, columns: str, filters: list[dict], page: int | None = None,
    pagesize: int | None = None,
) -> dict:
    params = {"columns": columns, "filters": filters}
    request = {"service": service, "format": "json", "params": params}
    if page is not None:
        request["page"] = page
    if pagesize is not None:
        request["pagesize"] = pagesize
    return request


def encode_mast_request(request_payload: dict) -> bytes:
    # Match the official MAST Python API example: quote the JSON string and
    # submit it as the form field named "request" (not quote_plus encoding).
    return ("request=" + quote(json.dumps(request_payload))).encode("utf-8")


def mast_query(request_payload: dict, timeout: float = 60.0) -> tuple[dict, bytes]:
    request = Request(
        MAST_INVOKE_URL,
        data=encode_mast_request(request_payload),
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "text/plain",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    max_retries = 2
    backoff_seconds = 2.0
    for attempt in range(max_retries + 1):
        try:
            with urlopen(request, timeout=float(timeout)) as response:
                raw = response.read()
            break
        except HTTPError as exc:
            retryable = exc.code in {408, 429} or 500 <= exc.code <= 599
            if not retryable or attempt >= max_retries:
                raise
        except (TimeoutError, socket.timeout, ConnectionError, URLError):
            if attempt >= max_retries:
                raise
        time.sleep(backoff_seconds * (2 ** attempt))
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("MAST returned a non-JSON response.") from exc
    if not isinstance(parsed, dict):
        raise ValueError("MAST response root must be a JSON object.")
    return parsed, raw


def validate_filters(filters: object) -> list[dict]:
    if not isinstance(filters, list) or not filters:
        raise ValueError("Filter specification must be a non-empty JSON array.")
    validated = []
    for index, item in enumerate(filters):
        if not isinstance(item, dict) or not isinstance(item.get("paramName"), str) or not item["paramName"].strip():
            raise ValueError(f"Filter {index} must contain a non-empty paramName.")
        values = item.get("values", [])
        if not isinstance(values, list):
            raise ValueError(f"Filter {index} values must be an array.")
        if not values and not item.get("freeText"):
            raise ValueError(f"Filter {index} must contain values or a freeText expression.")
        normalized = dict(item)
        normalized.setdefault("values", [])
        validated.append(normalized)
    return validated


def run(
    filters: list[dict],
    output_dir: Path,
    selection_rationale: str,
    selection_source_url: str,
    columns: str = "*",
    pagesize: int = 5000,
    max_records: int = 20000,
    timeout: float = 60.0,
    query_fn=mast_query,
    position: dict | None = None,
    exclude_tic_ids: list[str] | None = None,
) -> dict:
    filters = validate_filters(filters)
    position = validate_position(position)
    if position and any(
        str(item["paramName"]).casefold() in {"ra", "dec"} for item in filters
    ):
        raise ValueError("Do not supply ra/dec filters directly when using position; they are derived from the cone.")
    query_filters = filters + position_bbox_filters(position) if position else filters
    excluded_ids = []
    for value in exclude_tic_ids or []:
        match = re.fullmatch(r"(?:TIC\s*)?([0-9]{1,16})", str(value).strip(), flags=re.IGNORECASE)
        if not match:
            raise ValueError(f"Invalid excluded TIC identifier: {value!r}")
        excluded_ids.append(match.group(1))
    excluded_ids = sorted(set(excluded_ids))
    excluded_set = set(excluded_ids)
    if not selection_rationale.strip():
        raise ValueError("An explicit selection rationale is required.")
    if not selection_source_url.strip():
        raise ValueError("A source URL or protocol reference is required.")
    if not columns.strip():
        raise ValueError("MAST columns must not be empty.")
    if not 1 <= pagesize <= 50000:
        raise ValueError("pagesize must be between 1 and 50000.")
    if max_records < 1:
        raise ValueError("max_records must be positive.")

    output_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    filter_fingerprint = sha256_bytes(json.dumps(query_filters, sort_keys=True, separators=(",", ":")).encode())
    count_service = "Mast.Catalogs.Filtered.Tic"
    rows_service = "Mast.Catalogs.Filtered.Tic.Rows"
    count_column = "COUNT_BIG(*)"
    count_request = build_request(count_service, count_column, query_filters)
    count_response, count_raw = query_fn(count_request, timeout)
    (output_dir / "mast_count_response.json").write_bytes(count_raw)
    expected_count = _extract_count(count_response)
    if expected_count > max_records:
        raise ValueError(
            f"MAST count {expected_count} exceeds max_records={max_records}; "
            "tighten the predeclared filters or explicitly raise the safety limit."
        )

    all_rows: list[dict] = []
    page_records = []
    page_count = (expected_count + pagesize - 1) // pagesize
    for page in range(1, page_count + 1):
        request_payload = build_request(
            rows_service, columns, query_filters, page, pagesize
        )
        response, raw = query_fn(request_payload, timeout)
        rows = _extract_rows(response)
        page_path = output_dir / f"mast_tic_rows_page_{page:04d}.json"
        page_path.write_bytes(raw)
        page_records.append({
            "page": page,
            "row_count": len(rows),
            "request": request_payload,
            "response_file": page_path.name,
            "response_sha256": sha256_bytes(raw),
        })
        if len(rows) > pagesize:
            raise ValueError(f"MAST page {page} returned more than pagesize={pagesize}.")
        all_rows.extend(rows)
        if not rows and len(all_rows) < expected_count:
            raise ValueError(f"MAST returned an empty page {page} before the counted result set was complete.")

    tic_ids = [_find_tic_value(row) for row in all_rows]
    if len(tic_ids) != len(set(tic_ids)):
        raise ValueError("MAST returned duplicate TIC identifiers across the paged result set.")
    if len(all_rows) != expected_count:
        raise ValueError(
            f"MAST count/data mismatch: count query reported {expected_count}, "
            f"but paged rows returned {len(all_rows)}."
        )

    if position:
        cone_pairs = []
        for row, tic in zip(all_rows, tic_ids):
            row_ra = _row_coordinate(row, "ra")
            row_dec = _row_coordinate(row, "dec")
            separation = angular_separation_degrees(
                position["ra"], position["dec"], row_ra, row_dec
            )
            if separation <= position["radius"] + 1e-10:
                cone_pairs.append((row, tic))
    else:
        cone_pairs = list(zip(all_rows, tic_ids))
    outside_cone_count = len(all_rows) - len(cone_pairs)
    selected_pairs = [
        (row, tic) for row, tic in cone_pairs if tic not in excluded_set
    ]
    # MAST row ordering can vary between requests; freeze the output by numeric TIC ID.
    selected_pairs.sort(key=lambda item: int(item[1]))
    fieldnames = list(dict.fromkeys(
        [key for row, _ in selected_pairs for key in row.keys()]
        + ["tic_id", "selection_rationale", "selection_source_url"]
    ))
    csv_path = output_dir / "tic_sampling_frame.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row, tic in selected_pairs:
            output_row = dict(row)
            output_row.update({
                "tic_id": tic,
                "selection_rationale": selection_rationale,
                "selection_source_url": selection_source_url,
            })
            writer.writerow(output_row)

    finished = datetime.now(timezone.utc).isoformat()
    manifest = {
        "schema_version": "1.0",
        "sampling_frame_id": "THE_UNSEEN_MAST_TIC_FILTERED_FRAME",
        "generated_at_utc": finished,
        "started_at_utc": started,
        "source": {
            "service": rows_service,
            "count_service": count_service,
            "endpoint": MAST_INVOKE_URL,
            "selection_source_url": selection_source_url,
            "request_retry_policy": {"max_retries": 2, "initial_backoff_seconds": 2.0, "backoff_multiplier": 2.0},
        },
        "selection_protocol": {
            "rationale": selection_rationale,
            "filters": filters,
            "effective_query_filters": query_filters,
            "filters_sha256": sha256_bytes(json.dumps(filters, sort_keys=True, separators=(",", ":")).encode()),
            "effective_filters_sha256": filter_fingerprint,
            "columns_requested": columns,
            "position": position,
            "excluded_tic_ids": excluded_ids,
        },
        "query": {
            "count_request": count_request,
            "count_response_sha256": sha256_bytes(count_raw),
            "expected_row_count": expected_count,
            "pagesize": pagesize,
            "page_count": page_count,
            "pages": page_records,
        },
        "result": {
            "returned_row_count": len(all_rows),
            "raw_unique_tic_count": len(set(tic_ids)),
            "outside_position_cone_row_count": outside_cone_count,
            "within_position_cone_row_count": len(cone_pairs),
            "excluded_row_count": len(cone_pairs) - len(selected_pairs),
            "excluded_tic_ids": excluded_ids,
            "written_row_count": len(selected_pairs),
            "output_ordering": "ascending_numeric_tic_id",
            "unique_tic_count": len({tic for _, tic in selected_pairs}),
            "csv_file": csv_path.name,
            "csv_sha256": sha256_bytes(csv_path.read_bytes()),
        },
        "interpretation_limits": [
            "This is a TIC sampling frame generated from researcher-supplied filters, not a scientifically adjudicated cohort.",
            "The filter criteria and selection rationale must be justified independently of THE_UNSEEN outputs.",
            "TIC membership does not establish TESS observation availability, usable sectors, signal presence, or signal absence.",
            "No ExoFOP/TOI/CTOI/TCE cross-match or MAST light-curve product verification is performed by this command.",
            "A row absent from this query is not evidence of astrophysical absence; query scope is defined only by the exact filters and TIC release served at query time.",
        ],
    }
    manifest_path = output_dir / "tic_sampling_frame_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--filters-json", required=True, type=Path, help="JSON file containing the MAST filter array.")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--selection-rationale", required=True)
    parser.add_argument("--selection-source-url", required=True)
    parser.add_argument("--columns", default="*")
    parser.add_argument("--pagesize", type=int, default=5000)
    parser.add_argument("--max-records", type=int, default=20000)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--position-ra", type=float)
    parser.add_argument("--position-dec", type=float)
    parser.add_argument("--position-radius", type=float)
    parser.add_argument("--exclude-tic", action="append", default=[])
    args = parser.parse_args()
    position_values = (args.position_ra, args.position_dec, args.position_radius)
    if any(value is not None for value in position_values) and not all(
        value is not None for value in position_values
    ):
        parser.error("--position-ra, --position-dec, and --position-radius must be supplied together.")
    position = (
        {"ra": args.position_ra, "dec": args.position_dec, "radius": args.position_radius}
        if all(value is not None for value in position_values) else None
    )
    filters = validate_filters(json.loads(args.filters_json.read_text(encoding="utf-8")))
    manifest = run(
        filters=filters,
        output_dir=args.output_dir,
        selection_rationale=args.selection_rationale,
        selection_source_url=args.selection_source_url,
        columns=args.columns,
        pagesize=args.pagesize,
        max_records=args.max_records,
        timeout=args.timeout,
        position=position,
        exclude_tic_ids=args.exclude_tic,
    )
    print(json.dumps(manifest["result"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
