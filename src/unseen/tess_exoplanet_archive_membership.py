"""Audit TIC sampling-frame targets against NASA Exoplanet Archive PSCompPars.

The report is a source-scoped confirmed-planet catalogue cross-check. A missing
row is not evidence that a target is planet-free or astrophysically quiet.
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
from typing import Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TAP_SYNC_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
TABLE_NAME = "pscomppars"
TABLE_DOC_URL = "https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html"
TAP_DOC_URL = "https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html"
AUDIT_VERSION = "tess-exoplanet-archive-membership-audit-0.1.0"
SELECT_COLUMNS = (
    "pl_name,hostname,tic_id,discoverymethod,disc_year,"
    "pl_controv_flag,pl_orbper,pl_rade"
)


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def normalise_tic(value: object) -> str:
    match = re.fullmatch(r"\\s*(?:TIC\\s*)?([0-9]{1,16})(?:\\.0+)?\\s*", str(value), re.I)
    if not match:
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    numeric = int(match.group(1))
    if numeric <= 0:
        raise ValueError(f"TIC identifier must be positive: {value!r}")
    return str(numeric)


def read_candidate_frame(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Candidate frame has no CSV header.")
        columns = list(reader.fieldnames)
        tic_column = next(
            (column for column in columns if re.sub(r"[^a-z0-9]", "", column.casefold())
             in {"tic", "ticid", "id", "targetid"}),
            None,
        )
        if tic_column is None:
            raise ValueError("Candidate frame must include a TIC identifier column.")
        rows = list(reader)

    if not rows:
        raise ValueError("Candidate frame contains no target rows.")
    seen = set()
    for row_number, row in enumerate(rows, start=2):
        tic = normalise_tic(row.get(tic_column, ""))
        if tic in seen:
            raise ValueError(f"Candidate frame contains duplicate TIC {tic} (row {row_number}).")
        seen.add(tic)
        row["_canonical_tic_id"] = tic
    return columns, rows, tic_column


def build_adql_query(tic_ids: list[str]) -> str:
    if not tic_ids:
        raise ValueError("At least one TIC identifier is required.")
    canonical = sorted({normalise_tic(tic) for tic in tic_ids}, key=int)
    if len(canonical) != len(tic_ids):
        raise ValueError("TIC query batch contains duplicate identifiers.")
    id_list = ",".join(canonical)
    return (
        f"SELECT {SELECT_COLUMNS} FROM {TABLE_NAME} "
        f"WHERE tic_id IN ({id_list}) ORDER BY tic_id,pl_name"
    )


def query_exoplanet_archive(query: str, timeout: float = 60.0) -> bytes:
    payload = urlencode({"query": query, "format": "csv"}).encode("ascii")
    request = Request(
        TAP_SYNC_URL,
        data=payload,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "text/csv",
            "User-Agent": "THE_UNSEEN-Exoplanet-Archive-membership-audit/0.1.0",
        },
        method="POST",
    )
    with urlopen(request, timeout=float(timeout)) as response:
        if not 200 <= int(response.status) < 300:
            raise RuntimeError(f"NASA Exoplanet Archive TAP returned HTTP {response.status}.")
        raw = response.read()
    if not raw.strip():
        raise ValueError("NASA Exoplanet Archive TAP returned an empty response.")
    return raw


def parse_planet_snapshot(payload: bytes, requested_tics: set[str]) -> list[dict]:
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("NASA Exoplanet Archive response is not UTF-8 CSV.") from exc
    reader = csv.DictReader(io.StringIO(text))
    required = {"pl_name", "hostname", "tic_id"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError(
            "NASA Exoplanet Archive CSV does not contain the expected "
            "pl_name, hostname, and tic_id columns."
        )
    records = []
    for row_number, row in enumerate(reader, start=2):
        tic = normalise_tic(row.get("tic_id", ""))
        if tic not in requested_tics:
            raise ValueError(
                f"Archive returned TIC {tic}, which was not requested in this query batch."
            )
        records.append({
            "source_row_number": row_number,
            "tic_id": tic,
            "planet_name": row.get("pl_name"),
            "host_name": row.get("hostname"),
            "discovery_method": row.get("discoverymethod"),
            "discovery_year": row.get("disc_year"),
            "controversial_flag": row.get("pl_controv_flag"),
            "orbital_period_days": row.get("pl_orbper"),
            "planet_radius_earth": row.get("pl_rade"),
        })
    return records


def audit_tic_planet_membership(
    candidate_frame_path: Path,
    output_dir: Path,
    *,
    batch_size: int = 100,
    timeout: float = 60.0,
    query_fn: Callable[[str, float], bytes] | None = None,
) -> dict:
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or not 1 <= batch_size <= 500:
        raise ValueError("batch_size must be an integer between 1 and 500.")
    if timeout <= 0:
        raise ValueError("timeout must be positive.")
    candidate_frame_path = Path(candidate_frame_path)
    frame_bytes = candidate_frame_path.read_bytes()
    columns, candidate_rows, tic_column = read_candidate_frame(candidate_frame_path)
    tic_ids = [row["_canonical_tic_id"] for row in candidate_rows]
    query_fn = query_fn or query_exoplanet_archive

    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. Use a new directory for each archive snapshot."
        )
    all_planets = []
    batch_metadata = []
    batch_payloads = []
    for batch_index in range(0, len(tic_ids), batch_size):
        batch = tic_ids[batch_index:batch_index + batch_size]
        query = build_adql_query(batch)
        queried_at = datetime.now(timezone.utc).isoformat()
        raw = query_fn(query, timeout)
        if not isinstance(raw, bytes):
            raise TypeError("query_fn must return raw response bytes.")
        requested = set(batch)
        parsed = parse_planet_snapshot(raw, requested)
        snapshot_name = f"pscomppars_tic_batch_{len(batch_metadata) + 1:04d}.csv"
        batch_payloads.append((snapshot_name, raw))
        batch_metadata.append({
            "batch_number": len(batch_metadata) + 1,
            "requested_tic_count": len(batch),
            "requested_tic_ids": batch,
            "query": query,
            "queried_at_utc": queried_at,
            "response_bytes": len(raw),
            "response_sha256": sha256_bytes(raw),
            "raw_snapshot_file": str(Path("raw_snapshots") / snapshot_name),
            "returned_planet_row_count": len(parsed),
        })
        all_planets.extend(parsed)

    output_dir.mkdir(parents=True, exist_ok=True)
    snapshots_dir = output_dir / "raw_snapshots"
    snapshots_dir.mkdir()
    for snapshot_name, raw in batch_payloads:
        (snapshots_dir / snapshot_name).write_bytes(raw)

    planets_by_tic: dict[str, list[dict]] = {}
    for planet in all_planets:
        planets_by_tic.setdefault(planet["tic_id"], []).append(planet)

    targets = []
    for row_number, row in enumerate(candidate_rows, start=2):
        tic = row["_canonical_tic_id"]
        matches = planets_by_tic.get(tic, [])
        targets.append({
            "target_id": f"TIC {tic}",
            "candidate_frame_row_number": row_number,
            "membership_status": (
                "present_in_nasa_exoplanet_archive_pscomppars"
                if matches else
                "no_matching_tic_id_in_this_pscomppars_query_snapshot"
            ),
            "confirmed_planet_rows": matches,
            "permitted_interpretation": (
                "At least one PSCompPars row with this TIC ID was returned in the recorded TAP query."
                if matches else
                "No PSCompPars row with this TIC ID was returned in this query snapshot only; "
                "this does not establish that the star is planet-free or astrophysically quiet."
            ),
        })

    summary = {
        "candidate_target_count": len(targets),
        "targets_with_pscomppars_planet_rows": sum(bool(item["confirmed_planet_rows"]) for item in targets),
        "targets_without_pscomppars_match": sum(not item["confirmed_planet_rows"] for item in targets),
        "returned_planet_row_count": len(all_planets),
        "query_batch_count": len(batch_metadata),
    }
    report = {
        "schema_version": "1.0",
        "audit_version": AUDIT_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "archive": "NASA Exoplanet Archive",
            "table": TABLE_NAME,
            "tap_sync_url": TAP_SYNC_URL,
            "table_documentation_url": TABLE_DOC_URL,
            "tap_documentation_url": TAP_DOC_URL,
            "table_semantics": (
                "PSCompPars contains one composite-parameter row per planet; this audit "
                "uses tic_id cross-matches only and preserves all returned planet rows."
            ),
        },
        "candidate_frame": {
            "file_name": candidate_frame_path.name,
            "sha256": sha256_bytes(frame_bytes),
            "row_count": len(candidate_rows),
            "tic_column": tic_column,
            "tic_ids": tic_ids,
        },
        "query_batches": batch_metadata,
        "summary": summary,
        "targets": targets,
        "interpretation_limits": [
            "This audit checks only the NASA Exoplanet Archive PSCompPars table at the recorded query time.",
            "A missing TIC match is not evidence that no planet exists or that the target is astrophysically quiet.",
            "PSCompPars is a composite confirmed-planet table, not a complete catalogue of TESS candidates, TCEs, false positives, or variable stars.",
            "TIC cross-identifiers can be absent or incomplete; an unmatched TIC may still correspond to a known host under another identifier.",
            "The audit does not validate planet status independently of the archive, nor does it establish TESS sector coverage or public SPOC products.",
            "Raw CSV responses and query text are retained and hashed for reproducibility.",
        ],
    }
    report_path = output_dir / "nasa_exoplanet_archive_tic_membership_audit.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    report = audit_tic_planet_membership(
        args.candidate_frame,
        args.output_dir,
        batch_size=args.batch_size,
        timeout=args.timeout,
    )
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
