"""Validate that the Exo.MAST audit sector manifest matches frozen SPOC evidence."""
from __future__ import annotations
import argparse, csv, hashlib, json
from pathlib import Path
from typing import Any

def _json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value

def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate_sector_manifest(candidate_frame: Path, spoc_target_manifest: Path, spoc_audit: Path, exomast_manifest: Path) -> dict[str, Any]:
    frame_hash = _sha256(candidate_frame)
    spoc_targets_hash = _sha256(spoc_target_manifest)
    frame_meta, spoc, exo = _json(spoc_target_manifest), _json(spoc_audit), _json(exomast_manifest)
    if frame_hash != frame_meta.get("candidate_frame_csv_sha256"):
        raise ValueError("Candidate-frame CSV does not match its frozen SHA-256.")
    protocol = exo.get("selection_protocol", {})
    if protocol.get("candidate_frame_csv_sha256") != frame_hash:
        raise ValueError("Exo.MAST manifest does not pin the exact candidate-frame bytes.")
    if protocol.get("spoc_target_manifest_sha256") != spoc_targets_hash:
        raise ValueError("Exo.MAST manifest does not pin the exact SPOC target-manifest bytes.")
    if spoc.get("audit_status") != "completed":
        raise ValueError("SPOC product audit must have completed successfully.")
    provenance = spoc.get("provenance", {})
    if provenance.get("candidate_frame_csv_sha256") != frame_hash:
        raise ValueError("SPOC product audit candidate-frame hash does not match.")
    if provenance.get("target_manifest_sha256") != spoc_targets_hash:
        raise ValueError("SPOC product audit target-manifest hash does not match.")
    with candidate_frame.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "tic_id" not in reader.fieldnames:
            raise ValueError("Candidate frame must contain tic_id.")
        frame_tics = [str(int(row["tic_id"])) for row in reader]
    if len(frame_tics) != len(set(frame_tics)):
        raise ValueError("Candidate frame contains duplicate TIC identifiers.")
    target_ids = [str(item["target_id"]) for item in frame_meta.get("targets", [])]
    if len(target_ids) != len(set(target_ids)):
        raise ValueError("Frozen SPOC target manifest contains duplicate target IDs.")
    if set(frame_tics) != {value.removeprefix("TIC ") for value in target_ids}:
        raise ValueError("Candidate-frame TIC set does not match the frozen SPOC target manifest.")
    spoc_results = {str(item["tic_id"]): item for item in spoc.get("targets", [])}
    exo_results = {str(item["target_id"]): item for item in exo.get("targets", [])}
    if set(spoc_results) != set(frame_tics):
        raise ValueError("SPOC product audit TIC set differs from candidate frame.")
    if set(exo_results) != set(target_ids):
        raise ValueError("Exo.MAST manifest target set differs from SPOC target manifest.")
    for target_id in target_ids:
        tic = target_id.removeprefix("TIC ")
        sectors = sorted({int(s) for s in spoc_results[tic].get("sector_ids", [])})
        if not sectors:
            raise ValueError(f"{target_id}: SPOC product audit contains no verified sectors.")
        if exo_results[target_id].get("sector_ids") != sectors:
            raise ValueError(f"{target_id}: Exo.MAST sectors differ from verified SPOC sectors.")
        if spoc_results[tic].get("product_count", 0) < len(sectors):
            raise ValueError(f"{target_id}: product count is smaller than distinct sector count.")
    return {
        "validation_status": "passed",
        "candidate_frame_sha256": frame_hash,
        "spoc_target_manifest_sha256": spoc_targets_hash,
        "spoc_audit_sha256": _sha256(spoc_audit),
        "exomast_manifest_sha256": _sha256(exomast_manifest),
        "target_count": len(target_ids),
        "verified_sector_count": sum(len(spoc_results[value.removeprefix("TIC ")]["sector_ids"]) for value in target_ids),
        "target_ids": sorted(frame_tics, key=int),
        "interpretation": "This validates exact provenance and sector-scope agreement only; it makes no signal-presence, signal-absence, or quiet-star inference.",
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", type=Path, required=True)
    parser.add_argument("--spoc-target-manifest", type=Path, required=True)
    parser.add_argument("--spoc-audit", type=Path, required=True)
    parser.add_argument("--exomast-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = validate_sector_manifest(args.candidate_frame, args.spoc_target_manifest, args.spoc_audit, args.exomast_manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
