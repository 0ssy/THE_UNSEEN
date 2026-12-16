"""Cross-match a TIC sampling frame against a frozen NASA Exoplanet Archive PSCompPars snapshot.

The result is source-scoped catalogue membership, not a detector result or an
astrophysical absence/quiet-star classification.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TAP_SYNC_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
USER_AGENT = "THE_UNSEEN-NEA-membership-audit/0.1.0"
TABLE_NAME = "pscomppars"
WHERE_CLAUSE = "tic_id IS NOT NULL AND pl_controv_flag = 0"
SELECT_COLUMNS = (
    "pl_name, hostname, tic_id, pl_controv_flag, discoverymethod, "
    "disc_year, disc_facility, sy_pnum, sy_snum"
)
COUNT_QUERY = f"SELECT COUNT(*) AS row_count FROM {TABLE_NAME} WHERE {WHERE_CLAUSE}"
DATA_QUERY = (
    f"SELECT {SELECT_COLUMNS} FROM {TABLE_NAME} "
    f"WHERE {WHERE_CLAUSE} ORDER BY tic_id, pl_name"
)
TIC_KEYS = {"ticid", "id", "tic"}


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def normalise_tic(value: object) -> str:
    text = str(value).strip()
    match = re.fullmatch(r"(?:TIC\s*)?([0-9]{1,16})", text, flags=re.IGNORECASE)
    if not match:
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    return match.group(1)


def find_tic_column(fieldnames: list[str] | None) -> str:
    if not fieldnames:
        raise ValueError("Candidate frame has no CSV header.")
    for field in fieldnames:
        key = re.sub(r"[^a-z0-9]", "", field.casefold())
        if key in TIC_KEYS:
            return field
    raise ValueError("Candidate frame must include a TIC ID column (tic_id, TIC, or ID).")


def tap_query(query: str, timeout: float = 60.0) -> tuple[bytes, str]:
    body = urlencode({"query": query, "format": "csv", "maxrec": "100000"}).encode("utf-8")
    request = Request(
        TAP_SYNC_URL,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urlopen(request, timeout=float(timeout)) as response:
        raw = response.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("NASA Exoplanet Archive TAP returned non-UTF-8 CSV.") from exc
    if text.lstrip().startswith("<"):
        raise RuntimeError(f"NASA Exoplanet Archive TAP returned an HTML error page: {text[:500]}")
    return raw, text


def parse_csv(text: str) -> tuple[list[str], list[dict]]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("TAP response did not contain a CSV header.")
    rows = list(reader)
    if reader.fieldnames and any(None in row for row in rows):
        raise ValueError("TAP CSV contains rows with more values than its header.")
    return list(reader.fieldnames), rows


def fetch_snapshot(query_fn=tap_query, max_records: int = 100000, timeout: float = 60.0):
    if max_records < 1:
        raise ValueError("max_records must be positive.")
    if max_records > 100000:
        raise ValueError("max_records cannot exceed the TAP request cap of 100000.")
    count_raw, count_text = query_fn(COUNT_QUERY, timeout)
    count_fields, count_rows = parse_csv(count_text)
    if not count_rows:
        raise ValueError("TAP count query returned no count row.")
    count_key = next((key for key in count_fields if key.casefold() == "row_count"), None)
    if count_key is None:
        raise ValueError(f"TAP count response lacks row_count: {count_fields!r}")
    expected = int(count_rows[0][count_key])
    if expected < 0:
        raise ValueError("TAP returned a negative row count.")
    if expected > max_records:
        raise ValueError(
            f"NASA Exoplanet Archive count {expected} exceeds max_records={max_records}; "
            "raise the limit explicitly if this snapshot size is intended."
        )

    data_raw, data_text = query_fn(DATA_QUERY, timeout)
    fields, rows = parse_csv(data_text)
    if len(rows) != expected:
        raise ValueError(
            f"NASA Exoplanet Archive count/data mismatch: count={expected}, downloaded={len(rows)}."
        )
    tic_key = next((key for key in fields if key.casefold() == "tic_id"), None)
    if tic_key is None:
        raise ValueError("PSCompPars response did not include tic_id.")
    for row in rows:
        row[tic_key] = normalise_tic(row[tic_key])
    return {
        "count_raw": count_raw,
        "data_raw": data_raw,
        "count": expected,
        "fields": fields,
        "rows": rows,
        "count_query": COUNT_QUERY,
        "data_query": DATA_QUERY,
    }


def audit(candidate_frame: Path, output_dir: Path, max_records: int = 100000,
          timeout: float = 60.0, query_fn=tap_query) -> dict:
    with candidate_frame.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        tic_column = find_tic_column(reader.fieldnames)
        candidate_rows = list(reader)
    candidate_ids = []
    for index, row in enumerate(candidate_rows, start=2):
        try:
            candidate_ids.append(normalise_tic(row[tic_column]))
        except ValueError as exc:
            raise ValueError(f"Candidate frame row {index}: {exc}") from exc
    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("Candidate frame contains duplicate TIC identifiers.")

    snapshot = fetch_snapshot(query_fn=query_fn, max_records=max_records, timeout=timeout)
    output_dir.mkdir(parents=True, exist_ok=True)
    count_path = output_dir / "nea_pscomppars_count_response.csv"
    data_path = output_dir / "nea_pscomppars_snapshot.csv"
    count_path.write_bytes(snapshot["count_raw"])
    data_path.write_bytes(snapshot["data_raw"])

    matches: dict[str, list[dict]] = {}
    tic_key = next(key for key in snapshot["fields"] if key.casefold() == "tic_id")
    for source_row, row in enumerate(snapshot["rows"], start=2):
        matches.setdefault(row[tic_key], []).append({
            "source_row": source_row,
            "planet_name": row.get("pl_name"),
            "host_name": row.get("hostname"),
            "discovery_method": row.get("discoverymethod"),
            "discovery_year": row.get("disc_year"),
            "discovery_facility": row.get("disc_facility"),
            "controversial_flag": row.get("pl_controv_flag"),
        })

    results = []
    for candidate_row, tic in zip(candidate_rows, candidate_ids):
        source_matches = matches.get(tic, [])
        results.append({
            "tic_id": tic,
            "candidate_frame_row": len(results) + 2,
            "membership_status": (
                "matched_noncontroversial_pscomppars_record"
                if source_matches else "no_matching_record_in_this_snapshot"
            ),
            "matched_planet_records": source_matches,
            "permitted_interpretation": (
                "TIC ID matches one or more rows in this frozen PSCompPars query."
                if source_matches else
                "No matching TIC ID was found in this PSCompPars snapshot and query scope only."
            ),
        })

    manifest = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "archive": "NASA Exoplanet Archive",
            "table": TABLE_NAME,
            "tap_endpoint": TAP_SYNC_URL,
            "table_doi": "10.26133/NEA13",
            "table_documentation": "https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html",
        },
        "query": {
            "count_query": snapshot["count_query"],
            "data_query": snapshot["data_query"],
            "where_clause": WHERE_CLAUSE,
            "max_records": max_records,
            "count": snapshot["count"],
            "count_response_sha256": sha256_bytes(snapshot["count_raw"]),
            "data_response_sha256": sha256_bytes(snapshot["data_raw"]),
        },
        "candidate_frame": {
            "path": str(candidate_frame),
            "sha256": sha256_bytes(candidate_frame.read_bytes()),
            "tic_column": tic_column,
            "row_count": len(candidate_rows),
            "unique_tic_count": len(set(candidate_ids)),
        },
        "snapshot": {
            "path": data_path.name,
            "row_count": len(snapshot["rows"]),
            "unique_tic_count": len(matches),
            "count_response_path": count_path.name,
        },
        "membership_results": results,
        "interpretation_limits": [
            "PSCompPars is a catalogue of composite parameters for confirmed planets; this audit records TIC-keyed table membership, not an independent validation of a TESS signal.",
            "A non-controversial PSCompPars row does not establish that a planet transits in TESS data or that a particular TESS candidate is the same object.",
            "No matching TIC ID is not evidence that the star has no planets, that no signal exists, or that the target is a quiet-star control.",
            "TIC cross-identifiers may be absent or incomplete; source coverage and identifier completeness limit the membership audit.",
            "The source snapshot and exact query are preserved so results can be reproduced against this archive state.",
        ],
    }
    (output_dir / "nea_membership_audit.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--max-records", type=int, default=100000)
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    result = audit(args.candidate_frame, args.output_dir, args.max_records, args.timeout)
    matched = sum(item["membership_status"] == "matched_noncontroversial_pscomppars_record"
                  for item in result["membership_results"])
    print(json.dumps({
        "candidate_count": len(result["membership_results"]),
        "matched_tic_count": matched,
        "snapshot_rows": result["snapshot"]["row_count"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
