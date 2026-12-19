"""Build a fail-closed readiness report for the L 98-59 TESS candidate pool."""
from __future__ import annotations
import argparse, csv, hashlib, json
from pathlib import Path

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _load(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value

def _tic(value: object) -> str:
    text = str(value).strip().upper()
    if text.startswith("TIC "):
        text = text[4:].strip()
    if not text.isdigit():
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    return text

def build_readiness_report(candidate_frame: Path, source_adjudication: Path, spoc_audit: Path, exomast_cohort: Path, tce_linkage_summary: Path) -> dict:
    frame_hash = sha256_file(candidate_frame)
    source, spoc, exomast, tce = (_load(p) for p in (source_adjudication, spoc_audit, exomast_cohort, tce_linkage_summary))
    hashes = {
        "source adjudication": source.get("candidate_frame", {}).get("csv_sha256"),
        "SPOC product audit": spoc.get("provenance", {}).get("candidate_frame_csv_sha256"),
        "Exo.MAST TCE cohort": exomast.get("selection_protocol", {}).get("candidate_frame_csv_sha256"),
    }
    for label, observed in hashes.items():
        if observed != frame_hash:
            raise ValueError(f"{label} does not reference the exact candidate-frame bytes")
    source_summary = source.get("summary", {})
    if source_summary.get("quiet_star_labels_assigned") != 0:
        raise ValueError("Source adjudication unexpectedly assigns quiet-star labels")
    if source_summary.get("astrophysical_absence_labels_assigned") != 0:
        raise ValueError("Source adjudication unexpectedly assigns astrophysical-absence labels")
    if spoc.get("audit_status") != "completed":
        raise ValueError("SPOC product audit is not completed")
    ss = spoc.get("summary", {})
    if ss.get("targets_with_verified_public_products") != ss.get("target_count"):
        raise ValueError("Not every target has verified public SPOC products")
    if any(ss.get(k, 0) != 0 for k in ("targets_without_matching_public_products", "targets_with_download_errors", "targets_with_incomplete_inventory_or_integrity", "truncated_target_count")):
        raise ValueError("SPOC audit contains unavailable, failed, incomplete, or truncated targets")
    ts = tce.get("summary", {})
    if tce.get("audit_id") != "THE_UNSEEN_TESS_L98_59_EXACT_CONTEXT_TCE_LINKAGE_2026_12_16":
        raise ValueError("Unexpected exact-context TCE linkage audit identity")
    if ts.get("identity_context_gate_passed") is not True or ts.get("download_or_processing_errors") != 0 or ts.get("identity_failure_records") != 0:
        raise ValueError("Exact-context TCE linkage audit did not pass its identity/integrity gate")
    if ts.get("detector_evaluation_authorized") is not False:
        raise ValueError("TCE archive linkage must not authorize detector evaluation")
    if ts.get("records_processed") != ts.get("exact_context_records_found"):
        raise ValueError("Exact-context TCE record accounting is incomplete")
    if ts.get("precision_limited_only_measurement_links", 0) + ts.get("material_or_unresolved_measurement_conflict_links", 0) != ts.get("exact_context_records_found"):
        raise ValueError("Exact-context TCE measurement-conflict accounting is inconsistent")
    with candidate_frame.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("Candidate frame is empty")
    frame_ids = [_tic(row.get("tic_id") or row.get("ID")) for row in rows]
    if len(frame_ids) != len(set(frame_ids)):
        raise ValueError("Candidate frame contains duplicate TIC identifiers")
    def keyed(document: dict, key: str) -> dict[str, dict]:
        items = document.get(key)
        if not isinstance(items, list):
            raise ValueError(f"Expected {key} to be a list")
        result = {}
        for item in items:
            identifier = _tic(item.get("tic_id") or item.get("target_id"))
            if identifier in result:
                raise ValueError(f"Duplicate target {identifier} in {key}")
            result[identifier] = item
        return result
    maps = {"source adjudication": keyed(source, "targets"), "SPOC audit": keyed(spoc, "targets"), "Exo.MAST cohort": keyed(exomast, "targets"), "exact-context TCE linkage": keyed(tce, "targets")}
    expected = set(frame_ids)
    for label, mapping in maps.items():
        if set(mapping) != expected:
            raise ValueError(f"{label} target set differs from the frozen candidate frame")
    output_targets = []
    for tic in frame_ids:
        st, pt, et = maps["source adjudication"][tic], maps["SPOC audit"][tic], maps["Exo.MAST cohort"][tic]
        sectors = sorted({int(v) for v in pt.get("sector_ids", [])})
        exomast_sectors = sorted({int(v) for v in et.get("sector_ids", [])})
        if not sectors or sectors != exomast_sectors:
            raise ValueError(f"TIC {tic}: Exo.MAST sector scope does not exactly match verified SPOC sectors")
        product_count = int(pt.get("product_count", 0))
        if product_count < len(sectors):
            raise ValueError(f"TIC {tic}: product count is smaller than distinct verified sector count")
        flags = list(st.get("review_flags", []))
        # The committed 2026-12-16 source-adjudication artifact uses flat,
        # human-readable fields; accept the nested schema in synthetic fixtures
        # and future normalized reports as well.
        if st.get("review_flag"):
            flags.append(str(st["review_flag"]))
        if st.get("aavso_vsx_status") == "positional_vsx_match_within_query_radius":
            flags.append("AAVSO VSX positional match requires identity/variability review")
        if str(st.get("pscomppars", "")).startswith("matched"):
            flags.append("NASA Exoplanet Archive TIC association requires discovery-method review")
        membership = st.get("source_membership", {})
        if isinstance(membership, dict):
            vsx = membership.get("aavso_vsx", {})
            if vsx.get("status") == "positional_vsx_match_within_query_radius":
                flags.append("AAVSO VSX positional match requires identity/variability review")
            pscomp = membership.get("nasa_exoplanet_archive_pscomppars", {})
            if str(pscomp.get("status", "")).startswith("matched"):
                flags.append("NASA Exoplanet Archive TIC association requires discovery-method review")
        flags = sorted(set(str(v) for v in flags))
        tce_target = maps["exact-context TCE linkage"][tic]
        exact_tces = sorted({int(v) for v in tce_target.get("exact_context_tce_numbers", [])})
        precision_count = int(tce_target.get("precision_limited_only_count", 0))
        material_count = int(tce_target.get("material_or_unresolved_conflict_count", 0))
        skipped_count = int(tce_target.get("skipped_different_context_count", 0))
        if precision_count + material_count != len(exact_tces):
            raise ValueError(f"TIC {tic}: exact-context TCE accounting does not match TCE-number list")
        if material_count:
            tce_state = "identity_verified_material_measurement_conflict"
        elif precision_count:
            tce_state = "identity_verified_precision_limited_measurement_conflict"
        else:
            tce_state = "no_exact_context_link_established_in_audited_scope"
        output_targets.append({
            "tic_id": tic,
            "readiness_state": "catalogue_review_required" if flags else "candidate_for_independent_review",
            "review_flags": flags,
            "verified_spoc_product_count": product_count,
            "verified_sector_ids": sectors,
            "exact_context_tce_numbers": exact_tces,
            "exact_context_tce_linkage_state": tce_state,
            "precision_limited_only_tce_count": precision_count,
            "material_or_unresolved_tce_conflict_count": material_count,
            "different_context_tce_records_skipped": skipped_count,
            "exomast_tce_listing_audit_completed": True,
            "exact_context_tce_linkage_review_required": True,
            "independent_light_curve_review_required": True,
            "quiet_star_control_eligible": False,
            "positive_detection_label_eligible": False,
            "interpretation": "Archive and catalogue screening only; not a quiet-star control, confirmed positive, or validated negative."
        })
    if sum(t["precision_limited_only_tce_count"] for t in output_targets) != ts.get("precision_limited_only_measurement_links", 0):
        raise ValueError("Per-target precision-limited TCE counts do not match audit summary")
    if sum(t["material_or_unresolved_tce_conflict_count"] for t in output_targets) != ts.get("material_or_unresolved_measurement_conflict_links", 0):
        raise ValueError("Per-target material TCE conflict counts do not match audit summary")
    if sum(t["different_context_tce_records_skipped"] for t in output_targets) != ts.get("skipped_different_or_unverified_context_records", 0):
        raise ValueError("Per-target skipped TCE counts do not match audit summary")
    return {
        "schema_version": "1.0",
        "report_id": "THE_UNSEEN_TESS_L98_59_EVIDENCE_READINESS_GATE_V1",
        "candidate_frame": {"path": str(candidate_frame), "sha256": frame_hash, "target_count": len(frame_ids)},
        "input_audits": {
            "source_adjudication": str(source_adjudication), "source_adjudication_id": source.get("audit_id"),
            "spoc_product_audit": str(spoc_audit), "spoc_product_audit_id": spoc.get("audit_id"),
            "exomast_tce_cohort": str(exomast_cohort), "exomast_cohort_id": exomast.get("cohort_id"),
            "exact_context_tce_linkage_summary": str(tce_linkage_summary),
            "exact_context_tce_linkage_audit_id": tce.get("audit_id"),
            "exact_context_tce_linkage_artifact_id": tce.get("artifact_id")
        },
        "summary": {
            "candidate_count": len(output_targets),
            "catalogue_review_required": sum(t["readiness_state"] == "catalogue_review_required" for t in output_targets),
            "candidate_for_independent_review": sum(t["readiness_state"] == "candidate_for_independent_review" for t in output_targets),
            "quiet_star_controls_admitted": 0, "positive_detection_labels_admitted": 0,
            "exact_context_tce_records": ts.get("exact_context_records_found", 0),
            "strictly_supported_same_search_candidate_links": ts.get("supported_same_search_candidate_links", 0),
            "precision_limited_only_tce_links": ts.get("precision_limited_only_measurement_links", 0),
            "material_or_unresolved_tce_conflicts": ts.get("material_or_unresolved_measurement_conflict_links", 0),
            "different_context_tce_records_skipped": ts.get("skipped_different_or_unverified_context_records", 0),
            "independent_review_complete": False, "detector_evaluation_authorized": False
        },
        "targets": output_targets,
        "interpretation_limits": [
            "Candidate-for-independent-review is not a quiet-star or negative label.",
            "Catalogue non-matches are limited to the source snapshots and query radii recorded by upstream audits.",
            "Verified SPOC products establish archive provenance and availability, not event-window coverage, sensitivity, or signal absence.",
            "Exo.MAST TCE listing metadata is not independent detection evidence; exact TCE/DV linkage remains a separate gate.",
            "No detector or UERE output is used for target selection or readiness classification.",
            "Independent scientific review and target-specific injection-recovery are required before detector evaluation."
        ]
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", type=Path, required=True)
    parser.add_argument("--source-adjudication", type=Path, required=True)
    parser.add_argument("--spoc-audit", type=Path, required=True)
    parser.add_argument("--exomast-cohort", type=Path, required=True)
    parser.add_argument("--tce-linkage-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = build_readiness_report(args.candidate_frame, args.source_adjudication, args.spoc_audit, args.exomast_cohort, args.tce_linkage_summary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
