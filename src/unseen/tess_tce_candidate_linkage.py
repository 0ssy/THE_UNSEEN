"""Audit whether TESS SPOC CSV and DV XML products link to the same search TCE."""

from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


AUDIT_VERSION = "tess-tce-candidate-linkage-audit-0.2.0"


def _read_json(path: str | Path) -> dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read JSON object at {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object at {path}.")
    return value


def _number(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} is not a numeric value.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite.")
    return number


def _left_precision_diagnostic(left: float, right: float) -> dict:
    """Report whether right rounds to left's shortest decimal representation.

    This is descriptive only. It is not a measurement uncertainty, tolerance,
    or basis for changing the strict comparison result.
    """
    try:
        left_decimal = Decimal(str(left))
        right_decimal = Decimal(str(right))
        decimal_places = max(0, -left_decimal.as_tuple().exponent)
        quantum = Decimal(1).scaleb(-decimal_places)
        left_rounded = left_decimal.quantize(quantum, rounding=ROUND_HALF_EVEN)
        right_rounded = right_decimal.quantize(quantum, rounding=ROUND_HALF_EVEN)
    except (InvalidOperation, ValueError):
        return {
            "available": False,
            "reason": "Could not derive a finite decimal representation.",
            "diagnostic_only": True,
            "not_used_for_status": True,
        }
    return {
        "available": True,
        "left_value_decimal_places": decimal_places,
        "left_value_at_its_decimal_precision": str(left_rounded),
        "right_value_rounded_to_left_decimal_precision": str(right_rounded),
        "rounds_to_same_decimal_value": left_rounded == right_rounded,
        "diagnostic_only": True,
        "not_used_for_status": True,
        "interpretation": (
            "The values round to the same decimal value at the left-hand value's shortest "
            "decimal representation. This does not establish equality, measurement accuracy, "
            "or a calibrated uncertainty."
        ),
    }


def _measurement_check(name: str, left: Any, right: Any, tolerance: float, reference_uncertainty: Any = None) -> dict:
    a = _number(left, f"{name}.left")
    b = _number(right, f"{name}.right")
    difference = abs(a - b)
    result = {
        "left": a,
        "right": b,
        "absolute_difference": difference,
        "tolerance": tolerance,
        "matches": difference <= tolerance,
        "left_precision_diagnostic": _left_precision_diagnostic(a, b),
    }
    if reference_uncertainty is not None:
        uncertainty = _number(reference_uncertainty, f"{name}.reference_uncertainty")
        if uncertainty > 0:
            normalized_difference = difference / uncertainty
            result["reported_reference_uncertainty"] = uncertainty
            result["difference_in_reference_uncertainties"] = normalized_difference
            result["within_3_reference_uncertainties"] = normalized_difference <= 3.0
            result["uncertainty_diagnostic_only"] = True
            result["not_used_for_status"] = True
    return result


def audit_tess_tce_candidate_linkage(
    csv_card: dict[str, Any],
    xml_card: dict[str, Any],
    exomast_audit: dict[str, Any],
    mast_resolution: dict[str, Any],
    mast_download_manifest: dict[str, Any],
) -> dict[str, Any]:
    """Audit same-search TCE linkage; never infer independent astrophysical validation."""
    csv_case = csv_card.get("evidence_case")
    xml_case = xml_card.get("evidence_case")
    if not isinstance(csv_case, dict) or not isinstance(xml_case, dict):
        raise ValueError("Both cards must contain evidence_case objects.")
    csv_prov = csv_case.get("provenance", {})
    xml_prov = xml_case.get("provenance", {})
    if not isinstance(csv_prov, dict) or not isinstance(xml_prov, dict):
        raise ValueError("Both evidence cases must preserve provenance objects.")
    csv_signal = csv_case.get("signal", {})
    xml_signal = xml_case.get("signal", {})
    if csv_signal.get("candidate_present") is not True or xml_signal.get("candidate_present") is not True:
        raise ValueError("Both products must describe upstream TCE candidates.")
    if csv_signal.get("independent_validation") is not False or xml_signal.get("independent_validation") is not False:
        raise ValueError("Neither upstream card may claim independent validation.")

    source_fields = csv_prov.get("source_fields", {})
    preamble = csv_prov.get("archive_product_preamble", {})
    fit = csv_prov.get("selected_fit_values", {})
    if not isinstance(source_fields, dict) or not isinstance(preamble, dict) or not isinstance(fit, dict):
        raise ValueError("CSV card is missing source fields, product preamble, or selected fit values.")
    xml_root = xml_prov.get("root_metadata", {})
    xml_selected = xml_prov.get("selected_tce", {})
    xml_diagnostics = xml_prov.get("diagnostics", {})
    all_fit = xml_diagnostics.get("all_transits_fit", {})
    model = all_fit.get("model_parameters", {})
    all_fit_attributes = all_fit.get("attributes", {})
    if not all(isinstance(x, dict) for x in (xml_root, xml_selected, xml_diagnostics, all_fit, model, all_fit_attributes)):
        raise ValueError("DV XML card is missing required selected-TCE or all-transits-fit metadata.")

    exo_request = exomast_audit.get("request", {})
    exo_header = exomast_audit.get("tce_metadata", {}).get("DV Data Header", {})
    exo_primary = exomast_audit.get("tce_metadata", {}).get("DV Primary Header", {})
    if not all(isinstance(x, dict) for x in (exo_request, exo_header, exo_primary)):
        raise ValueError("Exo.MAST audit is missing request or DV metadata headers.")
    resolution_product = mast_resolution.get("product")
    if not isinstance(resolution_product, dict):
        raise ValueError("MAST resolver did not return a product manifest row.")

    tic_digits = str(csv_case.get("target_id", "")).removeprefix("TIC ")
    csv_tce_number = int(source_fields.get("tce_plnt_num", 0))
    exo_tce_number = int(exo_request.get("tce_number", 0))
    xml_tce_number = int(xml_selected.get("planet_number", 0))
    sector_range = preamble.get("sectors")
    search_id = preamble.get("search")
    exomast_search_id = exo_header.get("TESSDatetime")
    dvt_filename = Path(str(exo_primary.get("dvFileName", ""))).name
    dvt_suffix = "_dvt.fits"
    dvt_obs_id = dvt_filename[:-len(dvt_suffix)] if dvt_filename.endswith(dvt_suffix) else ""
    manifest_filename = resolution_product.get("productFilename")
    manifest_data_uri = resolution_product.get("dataURI")
    manifest_uri_filename = (
        manifest_data_uri.rsplit("/", 1)[-1]
        if isinstance(manifest_data_uri, str) else ""
    )
    downloaded_data_uri = mast_download_manifest.get("mast_data_uri")
    downloaded_hash = mast_download_manifest.get("file_sha256")
    xml_hash = xml_prov.get("product_file_sha256")

    xml_source_uri = ""
    source_url = xml_prov.get("source_url")
    if isinstance(source_url, str):
        xml_source_uri = parse_qs(urlparse(source_url).query).get("uri", [""])[0]

    identity_checks = {
        "same_tic_in_both_cards": csv_case.get("target_id") == xml_case.get("target_id") == f"TIC {tic_digits}",
        "exomast_target_identity_verified": (
            exomast_audit.get("archive_query_status") == "listed_metadata_retrieved"
            and exomast_audit.get("archive_target_identity_verified") is True
            and str(exo_request.get("tic_id")) == tic_digits
            and str(exo_header.get("TICID")) == tic_digits
        ),
        "same_tce_number": (
            csv_tce_number > 0
            and csv_tce_number == exo_tce_number == xml_tce_number
            and exomast_audit.get("listing_query", {}).get("matching_entry")
            == f"{sector_range}:TCE_{csv_tce_number}"
        ),
        "same_sector_range": (
            isinstance(sector_range, str)
            and sector_range == exo_request.get("sector_range")
            and isinstance(manifest_filename, str)
            and f"-{sector_range}-" in f"-{Path(manifest_filename).name}-"
            and isinstance(dvt_obs_id, str)
            and f"-{sector_range}-" in f"-{dvt_obs_id}-"
        ),
        "same_search_identifier": (
            isinstance(search_id, str)
            and search_id == exomast_search_id
            and isinstance(manifest_filename, str)
            and manifest_filename.startswith(search_id + "-")
            and dvt_obs_id == manifest_filename.removesuffix("_dvr.xml").removesuffix("_dvr.xml.gz")
        ),
        "manifest_product_matches_download": (
            isinstance(manifest_data_uri, str)
            and manifest_data_uri == downloaded_data_uri == xml_source_uri
            and manifest_uri_filename == manifest_filename
        ),
        "downloaded_xml_hash_matches_card": (
            isinstance(downloaded_hash, str)
            and downloaded_hash == xml_hash
            and len(downloaded_hash) == 64
        ),
        "all_transits_fit_converged": (
            xml_selected.get("all_transits_fit_full_convergence") is True
            and str(all_fit_attributes.get("fullConvergence", "")).lower() == "true"
        ),
    }

    exo_measurements = {
        "period_days": exo_header.get("TPERIOD"),
        "epoch_btjd": exo_header.get("TEPOCH"),
        "duration_hours": exo_header.get("TDUR"),
        "depth_ppm": exo_header.get("TDEPTH"),
        "fit_snr": exo_header.get("TSNR"),
        "maximum_mes": exo_header.get("MAXMES"),
        "observed_transit_count": exo_header.get("NTRANS"),
    }
    xml_fit_measurements = {
        "period_days": model.get("orbitalPeriodDays", {}).get("value"),
        "epoch_btjd": model.get("transitEpochBtjd", {}).get("value"),
        "duration_hours": model.get("transitDurationHours", {}).get("value"),
        "depth_ppm": model.get("transitDepthPpm", {}).get("value"),
        "fit_snr": all_fit_attributes.get("modelFitSnr"),
    }
    xml_fit_uncertainties = {
        "period_days": model.get("orbitalPeriodDays", {}).get("uncertainty"),
        "epoch_btjd": model.get("transitEpochBtjd", {}).get("uncertainty"),
        "duration_hours": model.get("transitDurationHours", {}).get("uncertainty"),
        "depth_ppm": model.get("transitDepthPpm", {}).get("uncertainty"),
    }
    xml_candidate_metrics = {
        "maximum_mes": xml_selected.get("candidate_metrics", {}).get("max_multiple_event_sigma"),
        "maximum_ses": xml_selected.get("candidate_metrics", {}).get("max_single_event_sigma"),
        "observed_transit_count": xml_selected.get("candidate_metrics", {}).get("observed_transit_count"),
    }
    fit_tolerances = {
        "period_days": 0.000003,
        "epoch_btjd": 0.0051,
        "duration_hours": 0.000001,
        "depth_ppm": 0.001,
        "fit_snr": 0.00001,
    }
    candidate_tolerances = {
        "maximum_mes": 0.000005,
        "maximum_ses": 0.00001,
        "observed_transit_count": 0.0,
    }
    fit_comparisons = {}
    for key, tolerance in fit_tolerances.items():
        left = fit.get(key)
        right = xml_fit_measurements.get(key)
        if left is None or right is None:
            fit_comparisons[key] = {
                "matches": False,
                "reason": "required mapped value is missing",
                "tolerance": tolerance,
            }
        else:
            fit_comparisons[key] = _measurement_check(key, left, right, tolerance, xml_fit_uncertainties.get(key))

    candidate_metric_comparisons = {}
    for key, tolerance in candidate_tolerances.items():
        left = fit.get(key)
        right = xml_candidate_metrics.get(key)
        if left is None or right is None:
            candidate_metric_comparisons[key] = {
                "matches": False,
                "reason": "required mapped value is missing",
                "tolerance": tolerance,
            }
        else:
            candidate_metric_comparisons[key] = _measurement_check(key, left, right, tolerance)

    exo_comparisons = {}
    exo_tolerances = {
        **fit_tolerances,
        "maximum_mes": candidate_tolerances["maximum_mes"],
        "observed_transit_count": candidate_tolerances["observed_transit_count"],
    }
    for key, tolerance in exo_tolerances.items():
        left = fit.get(key)
        right = exo_measurements.get(key)
        if left is None or right is None:
            exo_comparisons[key] = {
                "matches": False,
                "reason": "required mapped value is missing",
                "tolerance": tolerance,
            }
        else:
            exo_comparisons[key] = _measurement_check(f"csv_vs_exomast_{key}", left, right, tolerance)

    fit_period = _number(xml_fit_measurements["period_days"], "xml all-transits-fit period")
    tps_period = _number(xml_selected.get("tce_ephemeris", {}).get("period_days"), "xml TPS period")
    exomast_maxses = exo_header.get("MAXSES")
    xml_max_ses_in_mes = xml_selected.get("candidate_metrics", {}).get("max_ses_in_mes")
    if exomast_maxses is None or xml_max_ses_in_mes is None:
        maxses_semantics_check = {
            "matches": False,
            "reason": "Exo.MAST MAXSES or XML maxSesInMes is missing.",
            "tolerance": 0.00001,
        }
    else:
        maxses_semantics_check = _measurement_check(
            "exomast_MAXSES_vs_xml_max_ses_in_mes",
            exomast_maxses,
            xml_max_ses_in_mes,
            0.00001,
        )
    resfile = exo_primary.get("RESFILE")
    pin = manifest_filename.rsplit("-", 1)[-1].split("_", 1)[0] if isinstance(manifest_filename, str) else None

    identity_ok = all(identity_checks.values())
    fit_ok = all(item.get("matches") is True for item in fit_comparisons.values())
    candidate_metrics_ok = all(
        item.get("matches") is True for item in candidate_metric_comparisons.values()
    )
    exo_ok = all(item.get("matches") is True for item in exo_comparisons.values())
    if identity_ok and fit_ok and candidate_metrics_ok and exo_ok:
        status = "supported_same_search_candidate_link"
    elif not identity_checks["same_tic_in_both_cards"] or not identity_checks["exomast_target_identity_verified"]:
        status = "conflicting_target_identity"
    elif identity_ok:
        status = "same_search_context_with_measurement_conflict"
    else:
        status = "unresolved"

    return {
        "audit_version": AUDIT_VERSION,
        "status": status,
        "candidate_linkage_scope": "same_search_TCE_product_record_not_astrophysical_confirmation",
        "identity_checks": identity_checks,
        "fit_measurement_comparisons_csv_vs_xml_all_transits_fit": fit_comparisons,
        "candidate_metric_comparisons_csv_vs_xml_tps_candidate": candidate_metric_comparisons,
        "measurement_comparisons_csv_vs_exomast_dv_header": exo_comparisons,
        "statistic_semantics": {
            "csv_tce_max_sngle_ev": source_fields.get("tce_max_sngle_ev"),
            "xml_max_single_event_sigma": xml_candidate_metrics.get("maximum_ses"),
            "exomast_MAXSES": exomast_maxses,
            "xml_max_ses_in_mes": xml_max_ses_in_mes,
            "exomast_MAXSES_matches_xml_max_ses_in_mes": maxses_semantics_check,
            "policy": (
                "The CSV tce_max_sngle_ev field is compared with XML maxSingleEventSigma. "
                "Exo.MAST MAXSES instead matches XML maxSesInMes in this product; it is not "
                "compared directly with tce_max_sngle_ev or maxSingleEventSigma."
            ),
        },
        "tolerance_policy": {
            "scope": "provisional_pair_specific",
            "description": (
                "The field-specific tolerances in this audit are provisional comparison bounds "
                "for each tested archive product pair. They are not calibrated measurement "
                "uncertainties, global TESS thresholds, or defaults for other pipeline versions. "
                "The left-value decimal-rounding diagnostic is descriptive only and never relaxes "
                "these strict comparisons or changes the audit status."
            ),
        },
        "stage_specific_ephemerides": {
            "xml_tps_candidate_period_days": tps_period,
            "xml_all_transits_fit_period_days": fit_period,
            "absolute_difference_days": abs(tps_period - fit_period),
            "interpretation": (
                "TPS candidate ephemeris and DV all-transits-fit ephemeris are separate pipeline-stage measurements. "
                "The CSV mapping and Exo.MAST DVT metadata agree with the all-transits-fit values; the TPS period "
                "is retained separately and is not treated as a candidate-link failure."
            ),
        },
        "product_identity": {
            "csv_tce_id": source_fields.get("tceid"),
            "tce_number": csv_tce_number,
            "search_identifier": search_id,
            "dvt_observation_id": dvt_obs_id,
            "mast_manifest_product_filename": manifest_filename,
            "mast_data_uri": manifest_data_uri,
            "exomast_resfile": resfile,
            "exomast_resfile_exactly_matches_manifest": resfile == manifest_filename,
            "resfile_filename_mismatch_note": (
                "Exo.MAST RESFILE differs from the MAST manifest filename. The selected product was resolved "
                "from the exact DVT observation identifier and exact DVR XML suffix in the MAST manifest."
                if resfile != manifest_filename else None
            ),
            "mast_product_pin": pin,
            "xml_pipeline_task_id": xml_root.get("pipeline_task_id"),
            "xml_root_sectors_observed": xml_root.get("sectors_observed"),
            "sector_range_verification_source": (
                "exact sector-range tokens in the CSV preamble, Exo.MAST request, DVT observation ID, and MAST DVR XML filename"
            ),
            "pipeline_identifiers_are_not_assumed_equivalent": True,
            "csv_source_sha256": csv_prov.get("source_file_sha256"),
            "xml_source_sha256": xml_hash,
        },
        "interpretation_limits": [
            "This supports a same-search TCE product-record link for this one TIC/sector/TCE example; it is not an independent astrophysical validation.",
            "A TCE is an upstream pipeline detection, not a confirmed planet or false positive.",
            "The TESS DV XML RESFILE string did not exactly match the MAST product manifest filename in this example; the XML was selected by exact DVT observation ID and DVR XML product suffix.",
            "The XML pipelineTaskId and filename pin are preserved as distinct identifiers and are not assumed to share semantics.",
            "TPS candidate ephemeris and DV all-transits-fit ephemeris are different pipeline-stage measurements and must not be conflated.",
            "No first-public-availability claim is made from current archive retrieval.",
            "No observation completeness, calibrated sensitivity, noise, cadence, gap, or event-window coverage is inferred from the TCE products.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-card", required=True, type=Path)
    parser.add_argument("--xml-card", required=True, type=Path)
    parser.add_argument("--exomast-audit", required=True, type=Path)
    parser.add_argument("--mast-resolution", required=True, type=Path)
    parser.add_argument("--mast-download-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = audit_tess_tce_candidate_linkage(
        _read_json(args.csv_card),
        _read_json(args.xml_card),
        _read_json(args.exomast_audit),
        _read_json(args.mast_resolution),
        _read_json(args.mast_download_manifest),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "status": result["status"],
        "identity_checks_passed": sum(result["identity_checks"].values()),
        "identity_checks_total": len(result["identity_checks"]),
        "fit_measurements_passed": sum(x.get("matches") is True for x in result["fit_measurement_comparisons_csv_vs_xml_all_transits_fit"].values()),
        "fit_measurements_total": len(result["fit_measurement_comparisons_csv_vs_xml_all_transits_fit"]),
        "candidate_metrics_passed": sum(x.get("matches") is True for x in result["candidate_metric_comparisons_csv_vs_xml_tps_candidate"].values()),
        "candidate_metrics_total": len(result["candidate_metric_comparisons_csv_vs_xml_tps_candidate"]),
        "exomast_measurements_passed": sum(x.get("matches") is True for x in result["measurement_comparisons_csv_vs_exomast_dv_header"].values()),
        "exomast_measurements_total": len(result["measurement_comparisons_csv_vs_exomast_dv_header"]),
    }, indent=2, sort_keys=True))
    if result["status"] != "supported_same_search_candidate_link":
        raise SystemExit("Candidate linkage is not supported by all required identity and fit checks.")


if __name__ == "__main__":
    main()
