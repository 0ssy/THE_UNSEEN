"""Download and inventory source-backed ExoFOP TESS TOI/CTOI snapshots.

This is a candidate-pool builder, not an automatic scientific labeler or cohort
selector. It preserves raw source bytes and never infers astrophysical absence
from a missing catalogue row.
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
from urllib.request import Request, urlopen

SOURCE_TABLES = {
    "toi": {
        "url": "https://exofop.ipac.caltech.edu/tess/json/tois.csv",
        "filename": "exofop_toi_snapshot.csv",
        "title": "ExoFOP-TESS TOI table",
    },
    "ctoi": {
        "url": "https://exofop.ipac.caltech.edu/tess/json/ctois.csv",
        "filename": "exofop_ctoi_snapshot.csv",
        "title": "ExoFOP-TESS community candidate table",
    },
}
DISPOSITION_MAP = {
    "FP": "explicit_false_positive_or_nonplanetary",
    "FA": "explicit_false_positive_or_nonplanetary",
    "APC": "unresolved_or_ambiguous",
    "PC": "candidate_only_toi_tce",
    "CP": "documented_planet_host",
    "KP": "documented_planet_host",
}


def _normalise_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _pick(row: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    indexed = {_normalise_key(key): value for key, value in row.items() if key}
    for alias in aliases:
        value = indexed.get(_normalise_key(alias))
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def parse_csv_snapshot(payload: bytes, table_kind: str) -> list[dict]:
    if table_kind not in SOURCE_TABLES:
        raise ValueError(f"Unsupported ExoFOP table kind: {table_kind!r}")
    if not isinstance(payload, bytes) or not payload.strip():
        raise ValueError("Source table payload must be non-empty bytes.")
    text = payload.decode("utf-8-sig")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",|\\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    if not rows:
        raise ValueError("Source table contains no data rows.")

    parsed = []
    for row_number, row in enumerate(rows, start=2):
        tic = _pick(row, ("TIC ID", "TIC", "tid", "ticid"))
        if not tic or not re.fullmatch(r"[0-9]{1,16}", tic):
            continue
        toi = _pick(row, ("TOI", "toi", "toidesc", "ctoi", "ctoi desc", "Candidate Name"))
        candidate_tic = _pick(row, ("Candidate TIC ID", "candidate tic"))
        candidate_name = _pick(row, ("Candidate Name",))
        disposition = _pick(row, ("TFOPWG Disposition", "tfopwgdisp", "disposition", "Initial Community Disposition"))
        sectors = _pick(row, ("Sectors", "sectors"))
        tmag = _pick(row, ("TESS Mag", "TMag", "tmag"))
        parsed.append({
            "target_id": f"TIC {tic}",
            "tic_id": tic,
            "catalogue_entry_id": toi,
            "candidate_tic_id": candidate_tic,
            "candidate_name": candidate_name,
            "disposition_code": disposition.upper() if disposition else None,
            "disposition_stratum": DISPOSITION_MAP.get(disposition.upper()) if disposition else None,
            "sectors_raw": sectors,
            "tmag_raw": tmag,
            "source_row_number": row_number,
            "source_table": table_kind,
        })
    if not parsed:
        raise ValueError("No rows with a valid TIC identifier were found.")
    return parsed


def build_candidate_pool(toi_rows: list[dict], ctoi_rows: list[dict]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for kind, rows in (("toi", toi_rows), ("ctoi", ctoi_rows)):
        for row in rows:
            tic = row["tic_id"]
            target = grouped.setdefault(tic, {
                "target_id": row["target_id"],
                "tic_id": tic,
                "toi_entries": [],
                "ctoi_entries": [],
                "candidate_tic_ids_reported": [],
                "candidate_names_reported": [],
                "observed_sector_values_reported": [],
                "tmag_values_reported": [],
                "source_dispositions": [],
            })
            entry = {
                "catalogue_entry_id": row["catalogue_entry_id"],
                "disposition_code": row["disposition_code"],
                "disposition_stratum": row["disposition_stratum"],
                "source_row_number": row["source_row_number"],
            }
            target["toi_entries" if kind == "toi" else "ctoi_entries"].append(entry)
            if row.get("candidate_tic_id") and row["candidate_tic_id"] not in target["candidate_tic_ids_reported"]:
                target["candidate_tic_ids_reported"].append(row["candidate_tic_id"])
            if row.get("candidate_name") and row["candidate_name"] not in target["candidate_names_reported"]:
                target["candidate_names_reported"].append(row["candidate_name"])
            if row["sectors_raw"]:
                target["observed_sector_values_reported"].append(row["sectors_raw"])
            if row["tmag_raw"]:
                target["tmag_values_reported"].append(row["tmag_raw"])
            if kind == "toi" and row["disposition_code"]:
                target["source_dispositions"].append(row["disposition_code"])

    pool = []
    for tic in sorted(grouped, key=int):
        item = grouped[tic]
        mapped = {DISPOSITION_MAP.get(code) for code in item["source_dispositions"]}
        mapped.discard(None)
        item["disposition_strata_observed"] = sorted(mapped)
        item["disposition_scope"] = (
            "single_source_disposition_stratum"
            if len(mapped) == 1 and len(mapped) == len({DISPOSITION_MAP.get(c) for c in item["source_dispositions"]})
            else "mixed_or_unmapped_source_dispositions"
            if item["source_dispositions"]
            else "no_toi_disposition_reported"
        )
        item["catalogue_presence"] = {
            "toi_table": bool(item["toi_entries"]),
            "ctoi_table": bool(item["ctoi_entries"]),
        }
        item["scientific_warning"] = (
            "Catalogue membership and source disposition are time/version-specific. "
            "This inventory does not establish physical presence or absence, and a "
            "missing row in these two tables is not a negative-control label."
        )
        pool.append(item)
    return pool


def fetch_snapshot(url: str, timeout: float) -> tuple[bytes, dict]:
    request = Request(url, headers={"User-Agent": "THE_UNSEEN-ExoFOP-reference-snapshot/0.1.0"})
    queried_at = datetime.now(timezone.utc).isoformat()
    with urlopen(request, timeout=float(timeout)) as response:
        payload = response.read()
        metadata = {
            "url": url,
            "queried_at_utc": queried_at,
            "http_status": int(response.status),
            "content_type": response.headers.get("Content-Type"),
            "content_length_header": response.headers.get("Content-Length"),
            "last_modified": response.headers.get("Last-Modified"),
            "etag": response.headers.get("ETag"),
            "snapshot_sha256": hashlib.sha256(payload).hexdigest(),
            "bytes_downloaded": len(payload),
        }
    return payload, metadata


def run(output_dir: Path, timeout: float = 30.0) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    snapshots = {}
    parsed = {}
    for kind, spec in SOURCE_TABLES.items():
        payload, metadata = fetch_snapshot(spec["url"], timeout)
        snapshot_path = output_dir / spec["filename"]
        snapshot_path.write_bytes(payload)
        parsed[kind] = parse_csv_snapshot(payload, kind)
        snapshots[kind] = {
            **metadata,
            "title": spec["title"],
            "local_snapshot_file": snapshot_path.name,
            "parsed_row_count": len(parsed[kind]),
        }

    pool = build_candidate_pool(parsed["toi"], parsed["ctoi"])
    result = {
        "schema_version": "1.0",
        "inventory_id": "THE_UNSEEN_EXOFOP_TESS_REFERENCE_POOL",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_snapshots": snapshots,
        "summary": {
            "unique_tic_count": len(pool),
            "toi_row_count": len(parsed["toi"]),
            "ctoi_row_count": len(parsed["ctoi"]),
            "toi_disposition_target_counts": {
                stratum: sum(stratum in item["disposition_strata_observed"] for item in pool)
                for stratum in sorted(set(DISPOSITION_MAP.values()))
            },
            "tic_in_both_tables_count": sum(
                item["catalogue_presence"]["toi_table"] and item["catalogue_presence"]["ctoi_table"]
                for item in pool
            ),
        },
        "targets": pool,
        "interpretation_limits": [
            "This is a current source snapshot, not a historically frozen catalogue release.",
            "The two ExoFOP tables do not exhaust all TESS candidate, TCE, or false-alarm information.",
            "No target is automatically selected for the scientific cohort.",
            "No missing catalogue row is interpreted as astrophysical absence.",
            "Sector strings are preserved as reported and must be checked against MAST products.",
            "Source dispositions are recorded as catalogue statements, not independently adjudicated truth.",
        ],
    }
    output_path = output_dir / "exofop_tess_reference_pool.json"
    output_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, help="Directory for raw snapshots and inventory JSON")
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()
    result = run(Path(args.output_dir), args.timeout)
    print(json.dumps(result["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
