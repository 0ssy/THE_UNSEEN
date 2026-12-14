"""Metadata-only Exo.MAST/MAST TCE archive audit across a fixed TESS cohort.

TCE CSV catalogue availability is probed with HTTP HEAD, separately from
target-specific MAST observation product manifests; no candidate rows are read.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .tess_exomast_cross_reference import (
    BASE_URL,
    _request_json,
    _response_target_ids,
)
from .tess_mast_dvr_product_resolver import (
    classify_dv_resfile,
    select_dvr_product_for_obs_id,
    select_exact_dvr_product,
)


AUDIT_VERSION = "tess-exomast-reference-cohort-audit-0.4.0"
TCE_ENTRY_RE = re.compile(r"^(s[0-9]{4}-s[0-9]{4}):TCE_([0-9]+)$")
DVT_OBS_ID_RE = re.compile(r"^(tess[0-9]{13})-(s[0-9]{4}-s[0-9]{4})-([0-9]{16})-([0-9]{5})$")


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


def assess_dvt_observation_context(
    dvt_filename: str | None,
    tic_id: str,
    requested_sector_range: str,
    requested_search_identifier: str | None,
) -> dict:
    """Check whether the DVT filename describes the queried TIC/search/sectors.

    This is a file-context check only. The filename does not encode the TCE
    planet number and therefore cannot establish same-candidate identity.
    """
    if not isinstance(dvt_filename, str) or not dvt_filename.strip():
        return {
            "status": "missing_dvt_observation_id",
            "matches_target": False,
            "matches_search_identifier": False,
            "matches_sector_range": False,
            "mismatches": ["dvt_observation_id_missing"],
            "tce_number_verified_from_filename": False,
        }

    filename = Path(dvt_filename).name
    suffix = "_dvt.fits"
    observation_id = filename[:-len(suffix)] if filename.endswith(suffix) else filename
    match = DVT_OBS_ID_RE.fullmatch(observation_id)
    if not match:
        return {
            "status": "unparseable_dvt_observation_id",
            "observation_id": observation_id,
            "matches_target": False,
            "matches_search_identifier": False,
            "matches_sector_range": False,
            "mismatches": ["dvt_observation_id_unparseable"],
            "tce_number_verified_from_filename": False,
        }

    dvt_search, dvt_sector_range, dvt_tic_digits, product_pin = match.groups()
    expected_tic_digits = tic_id.zfill(16)
    matches_target = dvt_tic_digits == expected_tic_digits
    matches_search = (
        isinstance(requested_search_identifier, str)
        and bool(requested_search_identifier)
        and dvt_search == requested_search_identifier
    )
    matches_sector = dvt_sector_range == requested_sector_range
    mismatches = []
    if not matches_target:
        mismatches.append("target_identifier_mismatch")
    if not matches_search:
        mismatches.append(
            "search_identifier_mismatch"
            if requested_search_identifier else "requested_search_identifier_missing"
        )
    if not matches_sector:
        mismatches.append("sector_range_mismatch")

    return {
        "status": "same_search_context_file_match" if not mismatches else "different_search_context",
        "observation_id": observation_id,
        "dvt_search_identifier": dvt_search,
        "dvt_sector_range": dvt_sector_range,
        "dvt_tic_digits": dvt_tic_digits,
        "dvt_product_pin": product_pin,
        "requested_search_identifier": requested_search_identifier,
        "requested_sector_range": requested_sector_range,
        "requested_tic_digits": tic_id,
        "matches_target": matches_target,
        "matches_search_identifier": matches_search,
        "matches_sector_range": matches_sector,
        "mismatches": mismatches,
        "tce_number_verified_from_filename": False,
        "interpretation": (
            "The DVT filename agrees with the requested TIC, search identifier, and sector range. "
            "This verifies file context only; the selected TCE planet number still requires XML-level verification."
            if not mismatches else
            "The DVT filename does not fully agree with the requested TIC/search/sector context. "
            "The product may be a later or different pipeline context and must not be treated as a same-search TCE link."
        ),
    }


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


def _head_tce_csv_archive_product(tess_datetime: str, sector_range: str, timeout: float) -> dict:
    """Check catalogue CSV URL metadata with HEAD; never download candidate rows."""
    if not isinstance(tess_datetime, str) or not re.fullmatch(r"tess[0-9]{13}", tess_datetime):
        return {
            "status": "invalid_search_identifier",
            "method": "HEAD",
            "reason": "Exo.MAST TESSDatetime did not match the documented search-identifier shape.",
        }
    if not isinstance(sector_range, str) or not re.fullmatch(r"s[0-9]{4}-s[0-9]{4}", sector_range):
        return {
            "status": "invalid_sector_range",
            "method": "HEAD",
            "reason": "Sector range did not match sNNNN-sNNNN.",
        }

    filename = f"{tess_datetime}-{sector_range}_dvr-tcestats.csv"
    url = f"https://archive.stsci.edu/missions/tess/catalogs/tce/{filename}"
    request = Request(url, method="HEAD", headers={"User-Agent": "THE_UNSEEN-TCE-archive-audit/0.3.0"})
    checked_at = datetime.now(timezone.utc).isoformat()
    try:
        with urlopen(request, timeout=float(timeout)) as response:
            status_code = int(response.status)
            headers = response.headers
        status = "available" if 200 <= status_code < 300 else "http_status_unexpected"
        return {
            "status": status,
            "method": "HEAD",
            "url": url,
            "filename": filename,
            "checked_at_utc": checked_at,
            "http_status": status_code,
            "content_length": headers.get("Content-Length"),
            "last_modified": headers.get("Last-Modified"),
            "etag": headers.get("ETag"),
            "content_type": headers.get("Content-Type"),
            "response_body_downloaded": False,
            "interpretation": (
                "The catalogue product endpoint responded to a metadata-only HEAD request. "
                "This establishes current endpoint availability only, not first public availability."
            ),
        }
    except HTTPError as exc:
        headers = exc.headers or {}
        return {
            "status": "not_found_at_query_time" if exc.code == 404 else "http_error_unverified",
            "method": "HEAD",
            "url": url,
            "filename": filename,
            "checked_at_utc": checked_at,
            "http_status": int(exc.code),
            "last_modified": headers.get("Last-Modified"),
            "response_body_downloaded": False,
            "error": f"HTTP {exc.code}: {exc.reason}",
            "interpretation": (
                "The catalogue endpoint returned HTTP 404 at query time; this is an archive-path "
                "state, not evidence of physical absence or a non-detection."
                if exc.code == 404 else
                "The catalogue endpoint returned an HTTP error; product availability remains unverified."
            ),
        }
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        return {
            "status": "request_unavailable_or_unverified",
            "method": "HEAD",
            "url": url,
            "filename": filename,
            "checked_at_utc": checked_at,
            "response_body_downloaded": False,
            "error": f"{type(exc).__name__}: {exc}",
            "interpretation": "A failed metadata request does not establish product absence.",
        }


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
        "dvr_xml_product_resolved_tce_record_count": 0,
        "dvr_xml_unique_product_count": 0,
        "dvt_observation_context_exact_match_count": 0,
        "dvt_observation_context_different_context_count": 0,
        "dvt_observation_context_unverified_count": 0,
        "dvt_observation_context_search_mismatch_count": 0,
        "dvt_observation_context_sector_mismatch_count": 0,
        "dvt_observation_context_target_mismatch_count": 0,
        "tce_csv_archive_head_available_count": 0,
        "tce_csv_archive_head_not_found_count": 0,
        "tce_csv_archive_head_unverified_count": 0,
        "tce_csv_archive_head_not_probed_count": 0,
        "resfile_exact_match_tce_record_count": 0,
        "resfile_manifest_mismatch_tce_record_count": 0,
        "resfile_dvt_fits_not_comparable_count": 0,
        "resfile_unknown_type_count": 0,
        "resfile_missing_count": 0,
        "truncated_target_count": 0,
    }
    unique_dvr_xml_data_uris = set()
    tce_csv_head_cache = {}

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
            "unique_dvr_xml_product_count": 0,
            "target_archive_status": "not_queried",
        }
        target_xml_data_uris = set()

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
                "tce_csv_archive_head": {
                    "status": "not_probed_metadata_unavailable",
                    "method": "HEAD",
                    "response_body_downloaded": False,
                    "interpretation": "No metadata-verified TCE record was available to construct an exact catalogue URL.",
                },
            }
            try:
                info_result = _request_json(info_url, float(timeout))
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                record["metadata_status"] = "metadata_unavailable_or_invalid"
                summary["tce_csv_archive_head_not_probed_count"] += 1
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
            resfile_kind = classify_dv_resfile(resfile)
            record["dv_metadata"] = {
                "tess_datetime": tess_datetime,
                "dv_filename": dv_filename,
                "resfile": resfile,
                "resfile_product_type": resfile_kind,
                "dv_version": primary_header.get("DVVERSN"),
                "processing_version": primary_header.get("PROCVER"),
                "data_release": primary_header.get("DATA_REL"),
            }
            # Preserve the small, exact header subset needed by the downstream
            # same-search CSV/XML linkage audit. The full API response is not
            # copied into the evidence packet.
            record["tce_linkage_metadata"] = {
                "request": {
                    "tic_id": tic,
                    "tce_number": tce_number,
                    "sector_range": sector_range,
                    "expected_listing_entry": record["listing_entry"],
                },
                "listing_query": {"matching_entry": record["listing_entry"]},
                "tce_metadata": {
                    "DV Data Header": {
                        key: data_header.get(key)
                        for key in (
                            "TICID", "SECTORS", "TESSDatetime", "TPERIOD",
                            "TEPOCH", "TDUR", "TDEPTH", "TSNR", "MAXMES",
                            "MAXSES", "NTRANS",
                        )
                    },
                    "DV Primary Header": {
                        key: primary_header.get(key)
                        for key in ("TICID", "RESFILE", "dvFileName")
                    },
                },
            }
            if not record["target_identity_verified"]:
                summary["tce_csv_archive_head_not_probed_count"] += 1
                target_result["tce_records"].append(record)
                continue

            dvt_name = Path(str(dv_filename or "")).name
            dvt_suffix = "_dvt.fits"
            dvt_obs_id = dvt_name[:-len(dvt_suffix)] if dvt_name.endswith(dvt_suffix) else ""
            record["dvt_observation_id"] = dvt_obs_id or None
            context = assess_dvt_observation_context(
                dv_filename, tic, sector_range, tess_datetime
            )
            record["dvt_observation_context"] = context
            if context["status"] == "same_search_context_file_match":
                summary["dvt_observation_context_exact_match_count"] += 1
            elif context["status"] == "different_search_context":
                summary["dvt_observation_context_different_context_count"] += 1
                summary["dvt_observation_context_search_mismatch_count"] += (
                    not context["matches_search_identifier"]
                )
                summary["dvt_observation_context_sector_mismatch_count"] += (
                    not context["matches_sector_range"]
                )
                summary["dvt_observation_context_target_mismatch_count"] += (
                    not context["matches_target"]
                )
            else:
                summary["dvt_observation_context_unverified_count"] += 1

            if products is None:
                record["dvr_xml_manifest_status"] = "product_manifest_unavailable"
            else:
                if dvt_obs_id:
                    try:
                        exact_resfile = (
                            select_exact_dvr_product(products, resfile)
                            if resfile_kind == "dvr_xml"
                            else None
                        )
                        if exact_resfile and exact_resfile["status"] == "exact_product_resolved":
                            xml_selection = {
                                **exact_resfile,
                                "resolution_method": "exact_RESFILE_filename",
                                "preferred_filename_matches": True,
                            }
                        else:
                            xml_selection = select_dvr_product_for_obs_id(
                                products,
                                dvt_obs_id,
                                preferred_filename=resfile if resfile_kind == "dvr_xml" else None,
                            )
                        record["dvr_xml_manifest_status"] = xml_selection["status"]
                        if xml_selection.get("product"):
                            product = xml_selection["product"]
                            record["dvr_xml_product"] = {
                                "product_filename": product.get("productFilename"),
                                "data_uri": product.get("dataURI"),
                                "product_subgroup": product.get("productSubGroupDescription"),
                                "resfile_matches_manifest": (
                                    xml_selection.get("preferred_filename_matches", False)
                                    if resfile_kind == "dvr_xml"
                                    else None
                                ),
                                "resfile_comparison_status": (
                                    "exact_dvr_xml_filename_match"
                                    if resfile_kind == "dvr_xml" and xml_selection.get("preferred_filename_matches")
                                    else "different_dvr_xml_filename_but_dvt_observation_id_resolved"
                                    if resfile_kind == "dvr_xml"
                                    else "not_comparable_resfile_names_dvt_fits"
                                    if resfile_kind == "dvt_fits"
                                    else "missing_resfile"
                                    if resfile_kind == "missing"
                                    else "unrecognized_resfile_product_type"
                                ),
                            }
                            summary["dvr_xml_product_resolved_tce_record_count"] += 1
                            if isinstance(product.get("dataURI"), str):
                                unique_dvr_xml_data_uris.add(product["dataURI"])
                                target_xml_data_uris.add(product["dataURI"])
                            if resfile_kind == "dvr_xml":
                                if xml_selection.get("preferred_filename_matches"):
                                    summary["resfile_exact_match_tce_record_count"] += 1
                                else:
                                    summary["resfile_manifest_mismatch_tce_record_count"] += 1
                            elif resfile_kind == "dvt_fits":
                                summary["resfile_dvt_fits_not_comparable_count"] += 1
                            elif resfile_kind == "missing":
                                summary["resfile_missing_count"] += 1
                            else:
                                summary["resfile_unknown_type_count"] += 1
                    except Exception as exc:
                        record["dvr_xml_manifest_status"] = "manifest_selection_error"
                        record["dvr_xml_manifest_error"] = f"{type(exc).__name__}: {exc}"
                else:
                    record["dvr_xml_manifest_status"] = "dvt_observation_id_missing"

            # The TCE statistics CSV is a catalogue-level archive product, not a
            # per-target observation product. Probe its exact documented archive
            # URL independently of the target-specific MAST product manifest.
            record["tce_csv_manifest_status"] = "not_applicable_catalogue_level_product"
            if isinstance(tess_datetime, str) and tess_datetime:
                csv_cache_key = (tess_datetime, sector_range)
                if csv_cache_key in tce_csv_head_cache:
                    csv_check = dict(tce_csv_head_cache[csv_cache_key])
                    csv_check["reused_from_cache"] = True
                else:
                    csv_check = _head_tce_csv_archive_product(
                        tess_datetime, sector_range, float(timeout)
                    )
                    tce_csv_head_cache[csv_cache_key] = dict(csv_check)
                    csv_check["reused_from_cache"] = False
                record["expected_tce_csv_filename"] = csv_check.get("filename")
                record["tce_csv_archive_head"] = csv_check
                if csv_check["status"] == "available":
                    summary["tce_csv_archive_head_available_count"] += 1
                elif csv_check["status"] == "not_found_at_query_time":
                    summary["tce_csv_archive_head_not_found_count"] += 1
                else:
                    summary["tce_csv_archive_head_unverified_count"] += 1
            else:
                record["tce_csv_archive_head"] = {
                    "status": "tess_datetime_missing",
                    "method": "HEAD",
                    "response_body_downloaded": False,
                    "interpretation": "No archive URL was constructed because Exo.MAST did not supply TESSDatetime.",
                }
                summary["tce_csv_archive_head_not_probed_count"] += 1

            target_result["unique_dvr_xml_product_count"] = len(target_xml_data_uris)
            target_result["tce_records"].append(record)

        if not selected:
            target_result["target_archive_status"] = "no_tce_listed_for_selected_sectors"
        elif any(x["metadata_status"] == "retrieved_target_verified" for x in target_result["tce_records"]):
            target_result["target_archive_status"] = "tce_metadata_retrieved"
        else:
            target_result["target_archive_status"] = "tce_entries_listed_metadata_unavailable_or_unverified"
        cohort_results.append(target_result)

    summary["dvr_xml_unique_product_count"] = len(unique_dvr_xml_data_uris)
    summary["tce_csv_archive_head_unique_url_count"] = len({
        item["url"] for item in tce_csv_head_cache.values() if isinstance(item.get("url"), str)
    })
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
            "A resolved DVT observation ID is not automatically a same-search link: the embedded TIC, search identifier, and sector range are compared with the requested TCE context; even an exact file-context match does not verify the TCE planet number inside the XML.",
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
