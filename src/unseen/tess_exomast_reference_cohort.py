"""Metadata-only Exo.MAST/MAST TCE archive audit across a fixed TESS cohort."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote
from urllib.error import HTTPError, URLError

from .tess_exomast_cross_reference import (
    BASE_URL,
    _request_json,
    _response_target_ids,
)
from .tess_mast_dvr_product_resolver import (
    select_dvr_product_for_obs_id,
    select_exact_dvr_product,
)


AUDIT_VERSION = "tess-exomast-reference-cohort-audit-0.1.0"
TCE_ENTRY_RE = re.compile(r"^(s[0-9]{4}-s[0-9]{4}):TCE_([0-9]+)$")


def parse_tce_listing_entry(entry: str) -> tuple[str, int]:
    if not isinstance(entry, str):
        raise ValueError("TCE listing entry must be a string.")
    match = TCE_ENTRY_RE.fullmatch(entry.strip())
    if not match:
        raise ValueError(f"Unrecognized Exo.MAST TCE listing entry: {entry!r}")
    tce_number = int(match.group(2))
    if tce_number < 1:
        raise ValueError("TCE number must be positive.")
    return match.group(1), tce_number


def sector_range_overlaps(sector_range: str, requested_sectors: list[int]) -> bool:
    match = re.fullmatch(r"s([0-9]{4})-s([0-9]{4})", sector_range)
    if not match:
        return False
    first, last = int(match.group(1)), int(match.group(2))
    return any(first <= int(sector) <= last for sector in requested_sectors)


def _tic_digits(target_id: str) -> str:
    if not isinstance(target_id, str):
        raise ValueError("target_id must be a string such as 'TIC 24265684'.")
    match = re.fullmatch(r"TIC\s+([0-9]{1,16})", target_id.strip(), re.I)
    if not match:
        raise ValueError(f"Invalid TIC target identifier: {target_id!r}")
    return match.group(1)


def _product_manifest_digest(products) -> str:
    columns = list(getattr(products, "colnames", []) or [])
    rows = []
    for row in products:
        rows.append({
            field: str(row[field]) if row[field] is not None else None
            for field in columns
        })
    payload = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()


def _query_mast_products(tic: str) -> tuple[object | None, dict]:
    from astroquery.mast import Observations

    attempts = []
    product_table = None
    for method, criteria in (
        ("TESS_collection_TIC", {"obs_collection": "TESS", "target_name": [tic]}),
        ("TIC_name", {"target_name": [f"TIC {tic}"]}),
    ):
        try:
            observations = Observations.query_criteria(**criteria)
            observation_count = int(len(observations))
            if observation_count:
                products = Observations.get_product_list(observations)
                product_count = int(len(products))
                attempts.append({
                    "method": method,
                    "criteria": criteria,
                    "observation_count": observation_count,
                    "product_count": product_count,
                })
                if product_table is None or len(products) > len(product_table):
                    product_table = products
            else:
                attempts.append({
                    "method": method,
                    "criteria": criteria,
                    "observation_count": 0,
                    "product_count": 0,
                })
        except Exception as exc:
            attempts.append({
                "method": method,
                "criteria": criteria,
                "error": f"{type(exc).__name__}: {exc}",
                "observation_count": 0,
                "product_count": 0,
            })
    return product_table, {
        "attempts": attempts,
        "product_count": int(len(product_table)) if product_table is not None else 0,
        "product_manifest_sha256": _product_manifest_digest(product_table) if product_table is not None else None,
    }


def audit_reference_cohort(
    manifest: dict,
    *,
    timeout: float = 30.0,
    max_tce_entries_per_target: int = 50,
) -> dict:
    targets = manifest.get("targets")
    if not isinstance(targets, list) or not targets:
        raise ValueError("Cohort manifest must contain a non-empty targets list.")
    if timeout <= 0:
        raise ValueError("timeout must be positive.")
    if max_tce_entries_per_target < 1:
        raise ValueError("max_tce_entries_per_target must be positive.")

    cohort_results = []
    summary = {
        "target_count": len(targets),
        "listing_retrieved_count": 0,
        "selected_tce_entry_count": 0,
        "info_metadata_retrieved_count": 0,
        "target_identity_verified_count": 0,
        "dvr_xml_product_resolved_count": 0,
        "tce_csv_product_resolved_count": 0,
        "resfile_exact_match_count": 0,
        "resfile_manifest_mismatch_count": 0,
        "truncated_target_count": 0,
    }

    for target in targets:
        if not isinstance(target, dict):
            raise ValueError("Each cohort target must be an object.")
        target_id = target.get("target_id")
        tic = _tic_digits(target_id)
        sectors = target.get("sector_ids")
        if not isinstance(sectors, list) or not sectors:
            raise ValueError(f"{target_id} must declare one or more sector_ids.")
        requested_sectors = sorted({int(s) for s in sectors})
        if any(s < 1 or s > 9999 for s in requested_sectors):
            raise ValueError(f"{target_id} contains an invalid TESS sector ID.")

        target_result = {
            "target_id": target_id,
            "requested_sector_ids": requested_sectors,
            "listing_status": "not_queried",
            "listing_query": {},
            "product_manifest": {},
            "all_tce_listing_entries": [],
            "selected_tce_entries": [],
            "tce_records": [],
            "target_archive_status": "not_queried",
        }

        listing_url = f"{BASE_URL}/{quote(tic, safe='')}/tces/"
        try:
            listing = _request_json(listing_url, float(timeout))
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            target_result["listing_status"] = "listing_unavailable_or_invalid"
            target_result["listing_query"] = {
                "url": listing_url,
                "error": f"{type(exc).__name__}: {exc}",
            }
            target_result["target_archive_status"] = "listing_unavailable_or_invalid"
            cohort_results.append(target_result)
            continue

        entries = listing["response"].get("TCE")
        target_result["listing_query"] = {
            "url": listing_url,
            "http_status": listing["http_status"],
            "response_sha256": listing["response_sha256"],
        }
        if not isinstance(entries, list) or any(not isinstance(x, str) for x in entries):
            target_result["listing_status"] = "listing_response_unrecognized"
            target_result["target_archive_status"] = "listing_response_unrecognized"
            cohort_results.append(target_result)
            continue

        target_result["listing_status"] = "retrieved"
        target_result["all_tce_listing_entries"] = entries
        summary["listing_retrieved_count"] += 1
        selected = []
        invalid_entries = []
        for entry in entries:
            try:
                sector_range, tce_number = parse_tce_listing_entry(entry)
            except ValueError:
                invalid_entries.append(entry)
                continue
            if sector_range_overlaps(sector_range, requested_sectors):
                selected.append({
                    "listing_entry": entry,
                    "sector_range": sector_range,
                    "tce_number": tce_number,
                })
        selected.sort(key=lambda x: (x["sector_range"], x["tce_number"]))
        truncated = len(selected) > max_tce_entries_per_target
        if truncated:
            selected = selected[:max_tce_entries_per_target]
            summary["truncated_target_count"] += 1
        target_result["invalid_listing_entries"] = invalid_entries
        target_result["selected_tce_entries"] = selected
        target_result["selected_tce_entries_truncated"] = truncated
        summary["selected_tce_entry_count"] += len(selected)

        products, product_info = _query_mast_products(tic)
        target_result["product_manifest"] = product_info
        if products is None:
            target_result["product_manifest"]["status"] = "unavailable"
        else:
            target_result["product_manifest"]["status"] = (
                "retrieved" if len(products) else "retrieved_empty"
            )

        for selected_entry in selected:
            sector_range = selected_entry["sector_range"]
            tce_number = selected_entry["tce_number"]
            info_url = (
                f"{BASE_URL}/{quote(tic, safe='')}/info/"
                f"?tce={tce_number}&sector={quote(sector_range, safe='')}"
            )
            record = {
                **selected_entry,
                "info_query": {"url": info_url},
                "metadata_status": "not_queried",
                "target_identity_verified": False,
                "dvr_xml_manifest_status": "not_assessed",
                "tce_csv_manifest_status": "not_assessed",
            }
            try:
                info_result = _request_json(info_url, float(timeout))
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                record["metadata_status"] = "metadata_unavailable_or_invalid"
                record["info_query"]["error"] = f"{type(exc).__name__}: {exc}"
                target_result["tce_records"].append(record)
                continue

            info = info_result["response"]
            target_ids = _response_target_ids(info)
            record["info_query"].update({
                "http_status": info_result["http_status"],
                "response_sha256": info_result["response_sha256"],
            })
            record["returned_target_ids"] = target_ids
            record["target_identity_verified"] = target_ids == [tic]
            record["metadata_status"] = (
                "retrieved_target_verified"
                if record["target_identity_verified"]
                else "retrieved_target_identity_unverified_or_mismatched"
            )
            summary["info_metadata_retrieved_count"] += 1
            if record["target_identity_verified"]:
                summary["target_identity_verified_count"] += 1

            data_header = info.get("DV Data Header", {})
            primary_header = info.get("DV Primary Header", {})
            if not isinstance(data_header, dict):
                data_header = {}
            if not isinstance(primary_header, dict):
                primary_header = {}
            tess_datetime = data_header.get("TESSDatetime")
            dv_filename = primary_header.get("dvFileName")
            resfile = primary_header.get("RESFILE")
            record["dv_metadata"] = {
                "tess_datetime": tess_datetime,
                "dv_filename": dv_filename,
                "resfile": resfile,
                "dv_version": primary_header.get("DVVERSN"),
                "processing_version": primary_header.get("PROCVER"),
                "data_release": primary_header.get("DATA_REL"),
            }
            if not record["target_identity_verified"]:
                target_result["tce_records"].append(record)
                continue

            dvt_name = Path(str(dv_filename or "")).name
            dvt_suffix = "_dvt.fits"
            dvt_obs_id = dvt_name[:-len(dvt_suffix)] if dvt_name.endswith(dvt_suffix) else ""
            record["dvt_observation_id"] = dvt_obs_id or None

            if products is None:
                record["dvr_xml_manifest_status"] = "product_manifest_unavailable"
                record["tce_csv_manifest_status"] = "product_manifest_unavailable"
            else:
                if dvt_obs_id:
                    try:
                        exact_resfile = select_exact_dvr_product(products, resfile) if isinstance(resfile, str) and resfile else None
                        if exact_resfile and exact_resfile["status"] == "exact_product_resolved":
                            xml_selection = {
                                **exact_resfile,
                                "resolution_method": "exact_RESFILE_filename",
                                "preferred_filename_matches": True,
                            }
                        else:
                            xml_selection = select_dvr_product_for_obs_id(
                                products, dvt_obs_id, preferred_filename=resfile
                            )
                        record["dvr_xml_manifest_status"] = xml_selection["status"]
                        if xml_selection.get("product"):
                            product = xml_selection["product"]
                            record["dvr_xml_product"] = {
                                "product_filename": product.get("productFilename"),
                                "data_uri": product.get("dataURI"),
                                "product_subgroup": product.get("productSubGroupDescription"),
                                "resfile_matches_manifest": xml_selection.get("preferred_filename_matches", False),
                            }
                            summary["dvr_xml_product_resolved_count"] += 1
                            if xml_selection.get("preferred_filename_matches"):
                                summary["resfile_exact_match_count"] += 1
                            else:
                                summary["resfile_manifest_mismatch_count"] += 1
                    except Exception as exc:
                        record["dvr_xml_manifest_status"] = "manifest_selection_error"
                        record["dvr_xml_manifest_error"] = f"{type(exc).__name__}: {exc}"
                else:
                    record["dvr_xml_manifest_status"] = "dvt_observation_id_missing"

                if isinstance(tess_datetime, str) and tess_datetime:
                    csv_filename = f"{tess_datetime}-{sector_range}_dvr-tcestats.csv"
                    record["expected_tce_csv_filename"] = csv_filename
                    try:
                        csv_selection = select_exact_dvr_product(products, csv_filename)
                        record["tce_csv_manifest_status"] = csv_selection["status"]
                        if csv_selection.get("product"):
                            product = csv_selection["product"]
                            record["tce_csv_product"] = {
                                "product_filename": product.get("productFilename"),
                                "data_uri": product.get("dataURI"),
                                "product_subgroup": product.get("productSubGroupDescription"),
                            }
                            summary["tce_csv_product_resolved_count"] += 1
                    except Exception as exc:
                        record["tce_csv_manifest_status"] = "manifest_selection_error"
                        record["tce_csv_manifest_error"] = f"{type(exc).__name__}: {exc}"
                else:
                    record["tce_csv_manifest_status"] = "tess_datetime_missing"

            target_result["tce_records"].append(record)

        if not selected:
            target_result["target_archive_status"] = "no_tce_listed_for_selected_sectors"
        elif any(x["metadata_status"] == "retrieved_target_verified" for x in target_result["tce_records"]):
            target_result["target_archive_status"] = "tce_metadata_retrieved"
        else:
            target_result["target_archive_status"] = "tce_entries_listed_metadata_unavailable_or_unverified"
        cohort_results.append(target_result)

    return {
        "audit_version": AUDIT_VERSION,
        "cohort_id": manifest.get("cohort_id"),
        "queried_at_utc": datetime.now(timezone.utc).isoformat(),
        "selection_protocol": manifest.get("selection_protocol", {}),
        "target_manifest_sha256": manifest.get("_manifest_sha256"),
        "target_count": len(targets),
        "summary": summary,
        "interpretation_limits": [
            "A TCE listing is an upstream pipeline record, not a confirmed planet.",
            "No TCE listed for a selected sector is an archive-listing state, not evidence of physical absence or a non-detection.",
            "A missing or unavailable MAST product is an archive-availability state, not a non-detection.",
            "The audit reads archive metadata and product manifests only; it does not download candidate rows, XML files, or light curves.",
            "The cohort is purposive and is not a representative or mission-wide sample.",
            "A matching DVT observation ID and DVR XML product suffix support an archive product link but do not independently validate the astrophysical signal.",
            "An Exo.MAST RESFILE mismatch is recorded and is not silently overridden.",
        ],
        "targets": cohort_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--max-tce-entries-per-target", type=int, default=50)
    args = parser.parse_args()
    raw = args.manifest.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    if not isinstance(manifest, dict):
        raise SystemExit("Cohort manifest must be a JSON object.")
    manifest["_manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    result = audit_reference_cohort(
        manifest,
        timeout=args.timeout,
        max_tce_entries_per_target=args.max_tce_entries_per_target,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "cohort_id": result["cohort_id"],
        "summary": result["summary"],
        "target_statuses": [
            {"target_id": x["target_id"], "status": x["target_archive_status"]}
            for x in result["targets"]
        ],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
