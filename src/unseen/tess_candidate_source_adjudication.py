"""Combine source-scoped TIC catalogue checks without assigning astrophysical negatives."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
from typing import Any


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object at {path}.")
    return value


def _normalize_tic(value: object) -> str:
    match = re.fullmatch(r"(?:TIC\s*)?([0-9]{1,16})(?:\.0+)?", str(value or "").strip(), re.IGNORECASE)
    if not match:
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    return str(int(match.group(1)))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_adjudication_report(
    candidate_frame: Path,
    exofop_audit: dict[str, Any],
    nea_audit: dict[str, Any],
    tess_eb_audit: dict[str, Any],
    vsx_audit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Join exact TIC membership outcomes and enforce common-frame provenance."""
    frame_hash = _sha256(candidate_frame)
    with candidate_frame.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Candidate frame has no CSV header.")
        tic_column = next(
            (name for name in ("tic_id", "ID", "TIC", "ticid") if name in reader.fieldnames),
            None,
        )
        if tic_column is None:
            raise ValueError("Candidate frame has no recognized TIC column.")
        rows = list(reader)

    candidate_by_tic: dict[str, dict[str, Any]] = {}
    for row in rows:
        tic = _normalize_tic(row.get(tic_column))
        if tic in candidate_by_tic:
            raise ValueError(f"Candidate frame contains duplicate TIC {tic}.")
        candidate_by_tic[tic] = row
    if not candidate_by_tic:
        raise ValueError("Candidate frame contains no candidate TICs.")

    exofop_hash = exofop_audit.get("candidate_frame", {}).get("sha256")
    nea_hash = nea_audit.get("candidate_frame", {}).get("sha256")
    eb_hash = tess_eb_audit.get("candidate_frame_sha256")
    vsx_hash = (
        vsx_audit.get("candidate_frame", {}).get("sha256")
        if vsx_audit is not None else None
    )
    hashes = {
        "candidate_frame": frame_hash,
        "exofop_audit": exofop_hash,
        "nea_audit": nea_hash,
        "tess_eb_audit": eb_hash,
    }
    if vsx_audit is not None:
        hashes["aavso_vsx_audit"] = vsx_hash
    mismatches = {name: value for name, value in hashes.items() if value != frame_hash}
    if mismatches:
        raise ValueError(
            "Source audits do not all refer to the exact candidate-frame bytes: "
            + json.dumps(hashes, sort_keys=True)
        )

    exofop_targets = {
        _normalize_tic(item.get("target_id")): item
        for item in exofop_audit.get("targets", [])
    }
    nea_targets = {
        _normalize_tic(item.get("tic_id")): item
        for item in nea_audit.get("membership_results", [])
    }
    eb_targets = {
        _normalize_tic(item.get("target_id")): item
        for item in tess_eb_audit.get("targets", [])
    }
    vsx_targets = {
        _normalize_tic(item.get("target_id")): item
        for item in (vsx_audit or {}).get("targets", [])
    }
    expected = set(candidate_by_tic)
    source_maps = [
        ("ExoFOP", exofop_targets),
        ("NASA Exoplanet Archive PSCompPars", nea_targets),
        ("TESS-EBs v1.0", eb_targets),
    ]
    if vsx_audit is not None:
        source_maps.append(("AAVSO VSX", vsx_targets))
    for source_name, source_map in source_maps:
        if set(source_map) != expected:
            raise ValueError(
                f"{source_name} target set differs from candidate frame; "
                f"missing={sorted(expected - set(source_map))}, "
                f"extra={sorted(set(source_map) - expected)}"
            )

    snapshot_metadata = {
        item.get("snapshot_name"): {
            "sha256": item.get("sha256"),
            "row_count": item.get("row_count"),
            "unique_tic_count": item.get("unique_tic_count"),
        }
        for item in exofop_audit.get("catalogue_snapshots", [])
    }
    results = []
    for tic, row in candidate_by_tic.items():
        exo = exofop_targets[tic]
        nea = nea_targets[tic]
        eb = eb_targets[tic]
        toi_matches = exo.get("toi_matches", [])
        ctoi_matches = exo.get("ctoi_matches", [])
        planet_records = nea.get("matched_planet_records", [])
        eb_records = eb.get("matched_records", [])
        vsx = vsx_targets.get(tic) if vsx_audit is not None else None
        vsx_matches = (vsx or {}).get("matches", [])
        flags = []
        if toi_matches or ctoi_matches:
            flags.append("ExoFOP TOI/CTOI catalogue membership")
        if planet_records:
            flags.append("NASA Exoplanet Archive PSCompPars TIC membership")
        if eb_records:
            flags.append("TESS-EBs v1.0 catalogue membership")
        if vsx_matches:
            flags.append("AAVSO VSX positional variable-star match; inspect angular separation")
        results.append({
            "target_id": f"TIC {tic}",
            "tic_properties": {
                key: row.get(key)
                for key in ("ra", "dec", "Tmag", "Teff", "logg", "rad", "mass")
                if key in row
            },
            "source_membership": {
                "exofop_toi_ctoi": {
                    "status": exo.get("membership_status"),
                    "toi_match_count": len(toi_matches),
                    "ctoi_match_count": len(ctoi_matches),
                    "matches": {"toi": toi_matches, "ctoi": ctoi_matches},
                    "permitted_interpretation": exo.get("permitted_interpretation"),
                },
                "nasa_exoplanet_archive_pscomppars": {
                    "status": nea.get("membership_status"),
                    "matched_record_count": len(planet_records),
                    "records": planet_records,
                    "permitted_interpretation": nea.get("permitted_interpretation"),
                },
                "tess_ebs_v1_0": {
                    "status": eb.get("membership_status"),
                    "matched_signal_count": len(eb_records),
                    "records": eb_records,
                    "permitted_interpretation": eb.get("permitted_interpretation"),
                },
                "aavso_vsx": {
                    "status": (vsx or {}).get("membership_status", "not_assessed"),
                    "matched_record_count": len(vsx_matches),
                    "records": vsx_matches,
                    "vizier_server": (vsx or {}).get("vizier_server"),
                    "permitted_interpretation": (vsx or {}).get(
                        "permitted_interpretation", "No VSX audit was supplied."
                    ),
                },
            },
            "review_flags": flags,
            "adjudication_state": "candidate_pending_tce_and_public_product_review",
            "quiet_star_label": None,
            "astrophysical_absence_label": None,
        })

    return {
        "schema_version": "1.1",
        "report_status": "completed",
        "candidate_frame": {
            "path": str(candidate_frame),
            "sha256": frame_hash,
            "candidate_count": len(candidate_by_tic),
            "tic_ids": sorted(candidate_by_tic, key=int),
        },
        "source_snapshots": {
            "exofop": snapshot_metadata,
            "nasa_exoplanet_archive": {
                "table": nea_audit.get("source", {}).get("table"),
                "data_response_sha256": nea_audit.get("query", {}).get("data_response_sha256"),
                "count_response_sha256": nea_audit.get("query", {}).get("count_response_sha256"),
                "row_count": nea_audit.get("snapshot", {}).get("row_count"),
            },
            "tess_ebs_v1_0": {
                "catalogue_id": tess_eb_audit.get("source", {}).get("catalogue_id"),
                "catalogue_sha256": tess_eb_audit.get("source", {}).get("catalogue_sha256"),
                "vizier_server": tess_eb_audit.get("source", {}).get("vizier_server"),
                "catalogue_row_count": tess_eb_audit.get("catalogue_row_count"),
            },
            "aavso_vsx": (
                {
                    "catalogue_id": vsx_audit.get("source", {}).get("catalogue_id"),
                    "catalogue_page": vsx_audit.get("source", {}).get("catalogue_page"),
                    "table_page": vsx_audit.get("source", {}).get("table_page"),
                    "catalogue_release": vsx_audit.get("source", {}).get("catalogue_release"),
                    "query_response_sha256": vsx_audit.get("source", {}).get("query_response_sha256"),
                    "positional_match_radius_arcsec": vsx_audit.get("source", {}).get("positional_match_radius_arcsec"),
                    "mirror_order": vsx_audit.get("source", {}).get("mirror_order"),
                }
                if vsx_audit is not None else None
            ),
        },
        "summary": {
            "candidate_count": len(results),
            "exofop_toi_ctoi_match_count": sum(
                bool(x["source_membership"]["exofop_toi_ctoi"]["toi_match_count"]
                     or x["source_membership"]["exofop_toi_ctoi"]["ctoi_match_count"])
                for x in results
            ),
            "pscomppars_match_count": sum(
                x["source_membership"]["nasa_exoplanet_archive_pscomppars"]["matched_record_count"] > 0
                for x in results
            ),
            "tess_ebs_match_count": sum(
                x["source_membership"]["tess_ebs_v1_0"]["matched_signal_count"] > 0
                for x in results
            ),
            "aavso_vsx_positional_match_count": sum(
                x["source_membership"]["aavso_vsx"]["matched_record_count"] > 0
                for x in results
            ),
            "targets_with_any_catalogue_review_flag": sum(bool(x["review_flags"]) for x in results),
            "quiet_star_labels_assigned": 0,
            "astrophysical_absence_labels_assigned": 0,
        },
        "interpretation_limits": [
            "Catalogue membership is a source-specific flag and does not establish that a listed object caused a particular TESS signal.",
            "A non-match is limited to the exact catalogue snapshot, identifier cross-match, and query scope recorded here.",
            "No combination of these catalogue non-matches establishes that a target is planet-free, eclipsing-binary-free, astrophysically quiet, or absent of a signal.",
            "PSCompPars membership can refer to discoveries made by methods other than transit; inspect each matched record's discovery method and facility.",
            "AAVSO VSX matches are positional cross-identifications within the recorded radius; they are review flags, not proof of identity or cause.",
            "A VSX non-match is limited to the queried catalogue snapshot and radius and does not establish that a target is non-variable.",
            "This report does not assess Exo.MAST TCE listings, public SPOC product availability, usable cadence, sensitivity, or event-window coverage.",
            "All source reports must have the exact same candidate-frame SHA-256; mismatched snapshots are rejected.",
        ],
        "targets": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--exofop-audit", required=True, type=Path)
    parser.add_argument("--nea-audit", required=True, type=Path)
    parser.add_argument("--tess-eb-audit", required=True, type=Path)
    parser.add_argument("--vsx-audit", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = build_adjudication_report(
        args.candidate_frame,
        _read_json(args.exofop_audit),
        _read_json(args.nea_audit),
        _read_json(args.tess_eb_audit),
        _read_json(args.vsx_audit) if args.vsx_audit else None,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"output": str(args.output), "summary": report["summary"]}, indent=2))


if __name__ == "__main__":
    main()
