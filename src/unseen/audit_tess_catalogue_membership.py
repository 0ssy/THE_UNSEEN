"""Audit candidate TICs against frozen ExoFOP TOI/CTOI snapshots.

This tool reports catalogue membership only. It does not select targets, label
astrophysical truth, or treat missing catalogue entries as negative controls.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Iterable


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalise_tic(value: str) -> str:
    match = re.fullmatch(r"\\s*(?:TIC\\s*)?([0-9]{1,16})\\s*", str(value), re.IGNORECASE)
    if not match:
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    return match.group(1)


def read_csv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"{path} has no CSV header")
        rows = list(reader)
        return rows, list(reader.fieldnames)


def find_tic_column(columns: Iterable[str]) -> str:
    aliases = {"tic", "ticid", "tic_id", "tic id", "target_id", "targetid"}
    for column in columns:
        if re.sub(r"[^a-z0-9]", "", column.casefold()) in {
            re.sub(r"[^a-z0-9]", "", alias) for alias in aliases
        }:
            return column
    raise ValueError("CSV must contain a TIC identifier column")


def index_snapshot(path: Path, snapshot_name: str) -> tuple[dict[str, list[dict]], dict]:
    rows, columns = read_csv(path)
    tic_column = find_tic_column(columns)
    index: dict[str, list[dict]] = {}
    invalid_rows = 0
    for row_number, row in enumerate(rows, start=2):
        value = row.get(tic_column, "")
        try:
            tic = normalise_tic(value)
        except ValueError:
            invalid_rows += 1
            continue
        index.setdefault(tic, []).append({
            "source_row_number": row_number,
            "catalogue_entry_id": row.get("TOI") or row.get("CTOI") or row.get("Candidate Name"),
            "disposition": row.get("TFOPWG Disposition") or row.get("TESS Disposition")
                or row.get("Initial Community Disposition"),
        })
    metadata = {
        "snapshot_name": snapshot_name,
        "file_name": path.name,
        "sha256": sha256_file(path),
        "row_count": len(rows),
        "valid_tic_row_count": sum(len(value) for value in index.values()),
        "unique_tic_count": len(index),
        "invalid_tic_row_count": invalid_rows,
        "tic_column": tic_column,
    }
    return index, metadata


def audit_membership(
    candidate_path: Path,
    toi_snapshot: Path,
    ctoi_snapshot: Path,
) -> dict:
    candidates, columns = read_csv(candidate_path)
    tic_column = find_tic_column(columns)
    toi_index, toi_meta = index_snapshot(toi_snapshot, "ExoFOP-TESS TOI")
    ctoi_index, ctoi_meta = index_snapshot(ctoi_snapshot, "ExoFOP-TESS CTOI")

    seen: set[str] = set()
    results = []
    for row_number, row in enumerate(candidates, start=2):
        tic = normalise_tic(row.get(tic_column, ""))
        if tic in seen:
            raise ValueError(f"Candidate frame contains duplicate TIC {tic}")
        seen.add(tic)
        toi_matches = toi_index.get(tic, [])
        ctoi_matches = ctoi_index.get(tic, [])
        if toi_matches and ctoi_matches:
            membership = "present_in_toi_and_ctoi"
        elif toi_matches:
            membership = "present_in_toi_only"
        elif ctoi_matches:
            membership = "present_in_ctoi_only"
        else:
            membership = "no_matching_entry_in_these_two_exofop_snapshots"

        results.append({
            "target_id": f"TIC {tic}",
            "candidate_frame_row_number": row_number,
            "selection_rationale": row.get("selection_rationale"),
            "selection_source_url": row.get("selection_source_url"),
            "toi_membership": bool(toi_matches),
            "ctoi_membership": bool(ctoi_matches),
            "membership_status": membership,
            "toi_matches": toi_matches,
            "ctoi_matches": ctoi_matches,
            "permitted_interpretation": (
                "No matching TIC row in the supplied ExoFOP TOI and CTOI snapshots only; "
                "not evidence of astrophysical absence or signal-free status."
                if not toi_matches and not ctoi_matches
                else "Catalogue membership in the supplied snapshot(s); source disposition is not independently adjudicated."
            ),
        })

    return {
        "schema_version": "1.0",
        "audit_id": "THE_UNSEEN_TESS_EXOFOP_MEMBERSHIP_AUDIT",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_frame": {
            "file_name": candidate_path.name,
            "sha256": sha256_file(candidate_path),
            "row_count": len(candidates),
            "tic_column": tic_column,
        },
        "catalogue_snapshots": [toi_meta, ctoi_meta],
        "summary": {
            "candidate_target_count": len(results),
            "present_in_toi_and_ctoi": sum(x["membership_status"] == "present_in_toi_and_ctoi" for x in results),
            "present_in_toi_only": sum(x["membership_status"] == "present_in_toi_only" for x in results),
            "present_in_ctoi_only": sum(x["membership_status"] == "present_in_ctoi_only" for x in results),
            "no_matching_entry_in_these_two_snapshots": sum(
                x["membership_status"] == "no_matching_entry_in_these_two_exofop_snapshots" for x in results
            ),
        },
        "targets": results,
        "interpretation_limits": [
            "This audit covers only the exact supplied ExoFOP TOI and CTOI snapshot files.",
            "No match is not an astrophysical negative, a signal-free designation, or proof that no TCE or other catalogue record exists.",
            "The candidate frame must have been selected independently of THE_UNSEEN outputs.",
            "This report does not verify MAST product availability, sectors, cadence, flux columns, or FITS integrity.",
            "Catalogue dispositions are recorded as source statements and are not independent adjudications.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--toi-snapshot", required=True, type=Path)
    parser.add_argument("--ctoi-snapshot", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = audit_membership(args.candidate_frame, args.toi_snapshot, args.ctoi_snapshot)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
