"""Validate downloaded public TESS SPOC product inventory and FITS/CSV provenance."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object at {path}.")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_spoc_product_cohort(
    raw_manifest_path: Path,
    target_manifest_path: Path,
    output_dir: Path,
    candidate_frame_path: Path,
) -> dict[str, Any]:
    raw = _read_json(raw_manifest_path)
    targets_manifest = _read_json(target_manifest_path)
    target_manifest_bytes = target_manifest_path.read_bytes()
    target_manifest_hash = hashlib.sha256(target_manifest_bytes).hexdigest()
    if raw.get("target_manifest_sha256") != target_manifest_hash:
        raise ValueError("Raw retrieval manifest does not match the exact target-manifest bytes.")

    targets = targets_manifest.get("targets")
    if not isinstance(targets, list) or not targets:
        raise ValueError("Target manifest must contain a non-empty targets list.")
    target_ids = [item.get("target_id") for item in targets if isinstance(item, dict)]
    if len(target_ids) != len(targets) or any(not isinstance(value, str) or not value for value in target_ids):
        raise ValueError("Every target-manifest row must contain a non-empty target_id.")
    if len(target_ids) != len(set(target_ids)):
        raise ValueError("Target manifest contains duplicate target IDs.")
    expected_candidate_filename = targets_manifest.get("candidate_frame_csv")
    if expected_candidate_filename and Path(str(expected_candidate_filename)).name != candidate_frame_path.name:
        raise ValueError("Candidate-frame path does not match the filename recorded in the target manifest.")
    candidate_frame_hash = _sha256(candidate_frame_path)
    if candidate_frame_hash != targets_manifest.get("candidate_frame_csv_sha256"):
        raise ValueError("Candidate-frame CSV bytes do not match the target manifest SHA-256.")
    with candidate_frame_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "tic_id" not in reader.fieldnames:
            raise ValueError("Candidate-frame CSV must include the tic_id column.")
        frame_tics = []
        for row in reader:
            match = re.fullmatch(r"(?:TIC\s*)?([0-9]{1,16})(?:\.0+)?", str(row.get("tic_id") or "").strip(), re.IGNORECASE)
            if not match:
                raise ValueError(f"Invalid TIC identifier in candidate frame: {row.get('tic_id')!r}")
            frame_tics.append(str(int(match.group(1))))
    manifest_tics = []
    for target_id in target_ids:
        match = re.fullmatch(r"(?:TIC\s*)?([0-9]{1,16})", target_id, re.IGNORECASE)
        if not match:
            raise ValueError(f"Invalid target_id in target manifest: {target_id!r}")
        manifest_tics.append(str(int(match.group(1))))
    if len(frame_tics) != len(set(frame_tics)) or set(frame_tics) != set(manifest_tics):
        raise ValueError("Candidate-frame CSV TIC set does not exactly match the target manifest.")
    expected = set(target_ids)

    observations = {item.get("target_id"): item for item in raw.get("observations", [])}
    unavailable = {item.get("target_id"): item for item in raw.get("unavailable_targets", [])}
    errors = {item.get("target_id"): item for item in raw.get("download_errors", [])}
    for name, mapping in (("observations", observations), ("unavailable_targets", unavailable), ("download_errors", errors)):
        if len(mapping) != len(raw.get(name, [])):
            raise ValueError(f"Raw retrieval manifest contains duplicate target IDs in {name}.")
    if set(observations) & set(unavailable) or set(observations) & set(errors) or set(unavailable) & set(errors):
        raise ValueError("A target appears in more than one retrieval outcome.")
    reported = set(observations) | set(unavailable) | set(errors)
    if reported != expected:
        raise ValueError(
            f"Retrieval target set differs from target manifest; "
            f"missing={sorted(expected - reported)}, extra={sorted(reported - expected)}"
        )

    target_metadata = {item["target_id"]: item for item in targets}
    target_results = []
    integrity_issue_count = 0
    truncated_target_count = 0
    total_products = 0
    total_sectors = set()

    for target_id in target_ids:
        if target_id in unavailable:
            item = unavailable[target_id]
            target_results.append({
                "target_id": target_id,
                "status": "no_matching_public_products",
                "selection_counts": item.get("selection_counts", {}),
                "sector_ids": [],
                "product_count": 0,
                "product_inventory_complete": True,
                "integrity_checks": [],
                "permitted_interpretation": (
                    "No public SPOC 120-second products matched the current archive query. "
                    "This is an archive-availability state, not a non-detection or astrophysical absence."
                ),
            })
            continue
        if target_id in errors:
            item = errors[target_id]
            target_results.append({
                "target_id": target_id,
                "status": "download_or_search_error",
                "error_type": item.get("error_type"),
                "error": item.get("error"),
                "product_inventory_complete": False,
                "integrity_checks": [],
                "permitted_interpretation": (
                    "The archive search/download failed. No inference about signal presence or absence is permitted."
                ),
            })
            integrity_issue_count += 1
            continue

        observation = observations[target_id]
        counts = observation.get("selection_counts", {})
        available_count = int(counts.get("available_public_exposure_product_count", 0))
        available_sectors = {str(value) for value in counts.get("available_public_exposure_sector_ids", [])}
        source_files = observation.get("source_files", [])
        product_count = len(source_files)
        product_complete = product_count == available_count
        if not product_complete:
            truncated_target_count += 1

        downloaded_sectors = {str(item.get("sector_id")) for item in source_files if item.get("sector_id") is not None}
        sector_complete = downloaded_sectors == available_sectors and all(
            item.get("sector_id") is not None for item in source_files
        )
        checks = []
        target_issues = []
        for source_file in source_files:
            metadata = source_file.get("mast_product_metadata", {})
            csv_path = output_dir / str(source_file.get("path", ""))
            product_filename = metadata.get("product_filename")
            fits_candidates = list((output_dir / "fits").rglob(Path(str(product_filename)).name)) if product_filename else []
            fits_path = fits_candidates[0] if len(fits_candidates) == 1 else None

            csv_ok = csv_path.is_file() and _sha256(csv_path) == metadata.get("raw_csv_sha256")
            fits_ok = fits_path is not None and _sha256(fits_path) == metadata.get("fits_sha256")
            public_ok = str(metadata.get("data_rights", "")).strip().casefold() == "public"
            data_uri_ok = bool(str(metadata.get("data_uri", "")).strip())
            sector_id_ok = source_file.get("sector_id") is not None and str(source_file.get("sector_id")).strip() not in {"", "None"}
            author_ok = str(metadata.get("author", "")).strip().upper() == "SPOC"
            try:
                exposure_ok = math.isclose(float(metadata.get("exptime_seconds")), 120.0, rel_tol=0.0, abs_tol=1e-6)
            except (TypeError, ValueError):
                exposure_ok = False
            flux_ok = (
                metadata.get("flux_semantics_verified") is True
                and metadata.get("flux_field") in {"PDCSAP_FLUX", "SAP_FLUX"}
                and metadata.get("quality_column") == "QUALITY"
            )
            item_checks = {
                "csv_exists_and_sha256_matches": csv_ok,
                "fits_exists_and_sha256_matches": fits_ok,
                "data_rights_public": public_ok,
                "data_uri_present": data_uri_ok,
                "sector_id_present": sector_id_ok,
                "author_spoc": author_ok,
                "exposure_120_seconds": exposure_ok,
                "flux_and_quality_semantics_verified": flux_ok,
            }
            checks.append({
                "product_filename": product_filename,
                "sector_id": source_file.get("sector_id"),
                "data_uri": metadata.get("data_uri"),
                "fits_sha256": metadata.get("fits_sha256"),
                "csv_sha256": metadata.get("raw_csv_sha256"),
                "checks": item_checks,
            })
            failed = [name for name, passed in item_checks.items() if not passed]
            if failed:
                target_issues.append({
                    "product_filename": product_filename,
                    "failed_checks": failed,
                })

        total_products += product_count
        total_sectors.update(downloaded_sectors)
        complete = product_complete and sector_complete and not target_issues
        if not complete:
            integrity_issue_count += 1
        target_results.append({
            "target_id": target_id,
            "status": "verified_public_spoc_products" if complete else "product_inventory_or_integrity_incomplete",
            "selection_counts": counts,
            "sector_ids": sorted(downloaded_sectors, key=lambda value: int(value)),
            "available_sector_ids": sorted(available_sectors, key=lambda value: int(value)),
            "product_count": product_count,
            "available_public_product_count": available_count,
            "product_inventory_complete": product_complete,
            "sector_inventory_complete": sector_complete,
            "integrity_checks": checks,
            "integrity_issues": target_issues,
            "permitted_interpretation": (
                "Public SPOC 120-second product metadata and downloaded FITS/CSV bytes were verified for the listed sectors. "
                "This establishes product availability and provenance only; it does not establish signal presence, absence, or quiet-star status."
                if complete else
                "The product listing or downloaded evidence is incomplete or failed validation; do not use this target as a fully verified cohort member."
            ),
        })

    download_error_count = len(errors)
    unavailable_count = len(unavailable)
    incomplete_inventory_count = sum(
        1 for item in target_results
        if item["status"] == "product_inventory_or_integrity_incomplete"
    )
    if integrity_issue_count or download_error_count or truncated_target_count or incomplete_inventory_count:
        audit_status = "incomplete"
    elif unavailable_count:
        audit_status = "completed_with_unavailable_targets"
    else:
        audit_status = "completed"

    report = {
        "schema_version": "1.0",
        "audit_status": audit_status,
        "cohort_id": targets_manifest.get("cohort_id"),
        "target_manifest": {
            "path": str(target_manifest_path),
            "sha256": target_manifest_hash,
            "candidate_frame_csv_path": str(candidate_frame_path),
            "candidate_frame_csv_sha256": candidate_frame_hash,
            "candidate_frame_evidence_record": targets_manifest.get("candidate_frame_evidence_record"),
            "target_count": len(target_ids),
            "target_ids": target_ids,
        },
        "raw_retrieval_manifest": {
            "path": str(raw_manifest_path),
            "sha256": _sha256(raw_manifest_path),
            "fetcher_version": raw.get("fetcher_version"),
            "retrieval_started_at_utc": raw.get("retrieval_started_at_utc"),
            "retrieved_at_utc": raw.get("retrieved_at_utc"),
            "query_defaults": raw.get("query_defaults"),
        },
        "summary": {
            "target_count": len(target_ids),
            "targets_with_verified_public_products": sum(
                item["status"] == "verified_public_spoc_products" for item in target_results
            ),
            "targets_without_matching_public_products": unavailable_count,
            "targets_with_download_errors": download_error_count,
            "targets_with_incomplete_inventory_or_integrity": incomplete_inventory_count,
            "downloaded_product_count": total_products,
            "downloaded_sector_count": len(total_sectors),
            "truncated_target_count": truncated_target_count,
        },
        "targets": target_results,
        "interpretation_limits": [
            "The query is a current MAST snapshot and does not establish historical first-public-availability dates.",
            "Scope is public SPOC 120-second TESS light curves only; other cadences, authors and product types are not assessed.",
            "A target with no matching public product is an archive-availability state, not a non-detection or astrophysical absence.",
            "Product availability and FITS integrity do not establish that a target is quiet, planet-free, EB-free, or lacks a signal.",
            "The target pool is purposive and local to L 98-59; it is not a representative stellar sample.",
            "The audit does not assess Exo.MAST TCE completeness, detector recovery, observation sensitivity, or event-window coverage.",
        ],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-manifest", required=True, type=Path)
    parser.add_argument("--target-manifest", required=True, type=Path)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = validate_spoc_product_cohort(
        args.raw_manifest,
        args.target_manifest,
        args.output_dir,
        args.candidate_frame,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "audit_status": report["audit_status"], "summary": report["summary"]}, indent=2))
    if report["audit_status"] == "incomplete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
