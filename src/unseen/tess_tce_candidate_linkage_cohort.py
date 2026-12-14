"""Audit exact-context TESS TCE CSV/DV XML links for a frozen cohort.

Only records whose DVT filename context matches the target TIC, search
identifier, and sector range are downloaded. Different-context records are
reported as skipped, never treated as non-detections.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .download_tess_dvr_product import download_tess_dvr_evidence_card
from .tess_tce_candidate_linkage import audit_tess_tce_candidate_linkage
from .tess_tce_csv_adapter import build_tce_csv_evidence


AUDIT_VERSION = "tess-tce-exact-context-cohort-linkage-0.1.0"
ARCHIVE_HOST = "archive.stsci.edu"
ARCHIVE_PATH_PREFIX = "/missions/tess/catalogs/tce/"


def _load_json(path: str | Path) -> dict:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object at {path}.")
    return value


def _download_tce_csv(url: str, expected_filename: str, output: Path, *, timeout: float = 120.0) -> dict:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != ARCHIVE_HOST:
        raise ValueError("TCE CSV URL must use HTTPS on archive.stsci.edu.")
    if not parsed.path.startswith(ARCHIVE_PATH_PREFIX):
        raise ValueError("TCE CSV URL is outside the documented TESS catalogue path.")
    if Path(parsed.path).name != expected_filename:
        raise ValueError("TCE CSV URL filename does not match the archive audit record.")
    output.parent.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={"User-Agent": "THE_UNSEEN-TCE-linkage-audit/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                raise RuntimeError(f"TCE CSV download returned HTTP {response.status}.")
            final_url = response.geturl()
            final_parsed = urlparse(final_url)
            if (
                final_parsed.scheme != "https"
                or final_parsed.hostname != ARCHIVE_HOST
                or not final_parsed.path.startswith(ARCHIVE_PATH_PREFIX)
            ):
                raise RuntimeError("TCE CSV download redirected outside the approved archive path.")
            payload = response.read()
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not retrieve TCE CSV {expected_filename}: {exc}") from exc
    if not payload:
        raise RuntimeError(f"TCE CSV download was empty: {expected_filename}.")
    output.write_bytes(payload)
    return {
        "source_url": url,
        "filename": expected_filename,
        "file_size_bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "retrieved_by": "urllib.request",
    }


def _exomast_linkage_payload(record: dict) -> dict:
    linkage = record.get("tce_linkage_metadata")
    if not isinstance(linkage, dict):
        raise ValueError("Archive audit record lacks preserved tce_linkage_metadata.")
    return {
        "archive_query_status": (
            "listed_metadata_retrieved"
            if record.get("metadata_status") == "retrieved_target_verified"
            else "metadata_unverified"
        ),
        "archive_target_identity_verified": record.get("target_identity_verified") is True,
        **linkage,
    }


def select_exact_context_records(audit: dict) -> tuple[list[tuple[dict, dict]], list[dict]]:
    """Partition records by exact DVT context without interpreting skipped records."""
    exact_records = []
    skipped_records = []
    for target in audit.get("targets", []):
        for record in target.get("tce_records", []):
            context = record.get("dvt_observation_context", {})
            if context.get("status") != "same_search_context_file_match":
                skipped_records.append({
                    "target_id": target.get("target_id"),
                    "listing_entry": record.get("listing_entry"),
                    "reason": context.get("status", "context_status_missing"),
                    "interpretation": "Not linked or evaluated; archive context differs or is unverified.",
                })
                continue
            exact_records.append((target, record))
    return exact_records, skipped_records


def summarize_measurement_precision(linkage: dict) -> dict:
    """Describe precision-limited strict mismatches without changing audit status."""
    fit_group = linkage.get("fit_measurement_comparisons_csv_vs_xml_all_transits_fit", {})
    groups = {
        "csv_vs_xml_all_transits_fit": fit_group,
        "csv_vs_xml_tps_candidate": linkage.get("candidate_metric_comparisons_csv_vs_xml_tps_candidate", {}),
        "csv_vs_exomast_dv_header": linkage.get("measurement_comparisons_csv_vs_exomast_dv_header", {}),
    }
    strict_mismatches = []
    precision_limited = []
    material_or_unresolved = []
    for group_name, comparisons in groups.items():
        if not isinstance(comparisons, dict):
            continue
        for field_name, comparison in comparisons.items():
            if not isinstance(comparison, dict) or comparison.get("matches") is not False:
                continue
            item = {
                "comparison_group": group_name,
                "field": field_name,
                "absolute_difference": comparison.get("absolute_difference"),
                "strict_tolerance": comparison.get("tolerance"),
            }
            strict_mismatches.append(item)
            diagnostic = comparison.get("left_precision_diagnostic") or {}
            same_value_supported_by_fit_uncertainty = False
            if group_name == "csv_vs_exomast_dv_header":
                fit_comparison = fit_group.get(field_name, {}) if isinstance(fit_group, dict) else {}
                same_value_supported_by_fit_uncertainty = (
                    fit_comparison.get("left") == comparison.get("left")
                    and fit_comparison.get("right") == comparison.get("right")
                    and fit_comparison.get("left_precision_diagnostic", {}).get("rounds_to_same_decimal_value") is True
                    and fit_comparison.get("within_3_reference_uncertainties") is True
                )
            if (
                diagnostic.get("rounds_to_same_decimal_value") is True
                and (
                    comparison.get("within_3_reference_uncertainties") is True
                    or same_value_supported_by_fit_uncertainty
                )
            ):
                item["precision_support"] = (
                    "same-field allTransitsFit comparison and its reported uncertainty"
                    if same_value_supported_by_fit_uncertainty
                    else "comparison's reported reference uncertainty"
                )
                precision_limited.append(item)
            else:
                material_or_unresolved.append(item)
    return {
        "strict_mismatch_count": len(strict_mismatches),
        "strict_mismatches": strict_mismatches,
        "precision_limited_mismatch_fields": precision_limited,
        "material_or_unresolved_mismatch_fields": material_or_unresolved,
        "all_strict_mismatches_are_precision_limited": bool(strict_mismatches) and not material_or_unresolved,
        "interpretation": (
            "Descriptive only. A precision-limited classification requires agreement at the CSV "
            "left-value decimal precision and a difference within three reported reference "
            "uncertainties. It does not alter strict tolerances, comparison matches, or audit status."
        ),
    }


def audit_exact_context_records(audit: dict, output_dir: str | Path, *, timeout: float = 120.0) -> dict:
    """Download and compare only exact DVT-context TCE records from an archive audit."""
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    exact_records, skipped_records = select_exact_context_records(audit)

    results = []
    errors = []
    identity_failures = []
    for target, record in exact_records:
        target_id = target.get("target_id")
        tce_number = int(record.get("tce_number") or 0)
        data_uri = (record.get("dvr_xml_product") or {}).get("data_uri")
        csv_check = record.get("tce_csv_archive_head") or {}
        csv_url = csv_check.get("url")
        csv_filename = record.get("expected_tce_csv_filename")
        if (
            not record.get("target_identity_verified")
            or not isinstance(data_uri, str)
            or csv_check.get("status") != "available"
            or not isinstance(csv_url, str)
            or not isinstance(csv_filename, str)
            or tce_number < 1
        ):
            errors.append({
                "target_id": target_id,
                "listing_entry": record.get("listing_entry"),
                "error": "Exact context record is missing verified target identity, XML dataURI, available CSV URL, or TCE number.",
            })
            continue

        context = record["dvt_observation_context"]
        record_dir = output_dir / f"{target_id.replace(' ', '_')}_TCE_{tce_number}"
        record_dir.mkdir(parents=True, exist_ok=True)
        try:
            csv_path = record_dir / csv_filename
            csv_download = _download_tce_csv(csv_url, csv_filename, csv_path, timeout=timeout)
            csv_card = build_tce_csv_evidence(
                csv_path,
                tic_id=str(int(target_id.split()[-1])),
                tce_number=tce_number,
                source_url=csv_url,
            )
            csv_card_path = record_dir / "tce_csv_evidence_card.json"
            csv_card_path.write_text(json.dumps(csv_card, indent=2, sort_keys=True) + "\n", encoding="utf-8")

            xml_filename = data_uri.rsplit("/", 1)[-1]
            xml_path = record_dir / xml_filename
            xml_card, xml_download = download_tess_dvr_evidence_card(
                data_uri,
                xml_path,
                planet_number=tce_number,
            )
            xml_card_path = record_dir / "dvr_xml_evidence_card.json"
            xml_card_path.write_text(json.dumps(xml_card, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            xml_download_path = record_dir / "dvr_xml_download_manifest.json"
            xml_download_path.write_text(json.dumps(xml_download, indent=2, sort_keys=True) + "\n", encoding="utf-8")

            product = record["dvr_xml_product"]
            mast_resolution = {
                "status": record.get("dvr_xml_manifest_status"),
                "obs_id": record.get("dvt_observation_id"),
                "product": {
                    "productFilename": product.get("product_filename"),
                    "dataURI": product.get("data_uri"),
                },
            }
            exomast_payload = _exomast_linkage_payload(record)
            exomast_path = record_dir / "exomast_linkage_metadata.json"
            exomast_path.write_text(json.dumps(exomast_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            mast_resolution_path = record_dir / "mast_resolution.json"
            mast_resolution_path.write_text(json.dumps(mast_resolution, indent=2, sort_keys=True) + "\n", encoding="utf-8")

            linkage = audit_tess_tce_candidate_linkage(
                csv_card,
                xml_card,
                exomast_payload,
                mast_resolution,
                xml_download,
            )
            identity_ok = all(linkage.get("identity_checks", {}).values())
            if not identity_ok:
                identity_failures.append({
                    "target_id": target_id,
                    "listing_entry": record.get("listing_entry"),
                    "identity_checks": linkage.get("identity_checks"),
                })
            measurement_interpretation = summarize_measurement_precision(linkage)
            linkage_record = {
                "target_id": target_id,
                "listing_entry": record.get("listing_entry"),
                "tce_number": tce_number,
                "dvt_observation_id": context.get("observation_id"),
                "dvt_search_identifier": context.get("dvt_search_identifier"),
                "dvt_sector_range": context.get("dvt_sector_range"),
                "exomast_resfile": (record.get("dv_metadata") or {}).get("resfile"),
                "exomast_resfile_product_type": (record.get("dv_metadata") or {}).get("resfile_product_type"),
                "resfile_comparison_status": (record.get("dvr_xml_product") or {}).get("resfile_comparison_status"),
                "mast_dvr_xml_product_filename": product.get("product_filename"),
                "mast_dvr_xml_data_uri": data_uri,
                "tce_csv_download": csv_download,
                "dvr_xml_download": xml_download,
                "identity_checks_all_passed": identity_ok,
                "measurement_interpretation": measurement_interpretation,
                "linkage_audit": linkage,
            }
            linkage_path = record_dir / "candidate_linkage_audit.json"
            linkage_path.write_text(json.dumps(linkage_record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            results.append(linkage_record)
        except Exception as exc:
            errors.append({
                "target_id": target_id,
                "listing_entry": record.get("listing_entry"),
                "error": f"{type(exc).__name__}: {exc}",
            })

    statuses = [item["linkage_audit"]["status"] for item in results]
    summary = {
        "audit_version": AUDIT_VERSION,
        "source_archive_audit_version": audit.get("audit_version"),
        "source_manifest": audit.get("cohort_id"),
        "exact_context_records_found": len(exact_records),
        "records_processed": len(results),
        "skipped_different_or_unverified_context_records": len(skipped_records),
        "supported_same_search_candidate_links": statuses.count("supported_same_search_candidate_link"),
        "same_search_context_with_measurement_conflict": statuses.count("same_search_context_with_measurement_conflict"),
        "precision_limited_only_measurement_links": sum(
            item["measurement_interpretation"]["all_strict_mismatches_are_precision_limited"]
            for item in results
        ),
        "material_or_unresolved_measurement_conflict_links": sum(
            bool(item["measurement_interpretation"]["material_or_unresolved_mismatch_fields"])
            for item in results
        ),
        "identity_failure_records": len(identity_failures),
        "download_or_processing_errors": len(errors),
        "skipped_records": skipped_records,
        "identity_failures": identity_failures,
        "errors": errors,
        "records": results,
        "detector_evaluation_authorized": False,
        "interpretation_limits": [
            "Only exact DVT filename contexts were processed; different-context records were skipped, not interpreted as non-detections.",
            "A same-search TCE CSV/DV XML product link is archive-record correspondence, not independent astrophysical validation.",
            "Measurement conflicts remain visible and do not relax the pair-specific strict tolerances.",
            "No ExoFOP disposition is supplied to the evidence adapters.",
            "This workflow does not estimate observation completeness or population-level detection performance.",
        ],
    }
    summary["identity_context_gate_passed"] = bool(results) and not errors and not identity_failures
    summary_path = output_dir / "candidate_linkage_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not summary["identity_context_gate_passed"]:
        raise RuntimeError(
            "Exact-context TCE linkage did not pass; inspect candidate_linkage_summary.json."
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", required=True, type=Path, help="Exact Exo.MAST archive audit JSON.")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()
    summary = audit_exact_context_records(_load_json(args.audit), args.output_dir, timeout=args.timeout)
    print(json.dumps({
        "output_dir": str(args.output_dir),
        "exact_context_records_found": summary["exact_context_records_found"],
        "records_processed": summary["records_processed"],
        "supported_links": summary["supported_same_search_candidate_links"],
        "measurement_conflicts": summary["same_search_context_with_measurement_conflict"],
        "identity_context_gate_passed": summary["identity_context_gate_passed"],
        "detector_evaluation_authorized": False,
    }, indent=2))


if __name__ == "__main__":
    main()
