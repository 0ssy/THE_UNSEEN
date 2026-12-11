"""Adapter for official Kepler long- or short-cadence light-curve FITS files.

This module summarizes supplied products; it does not run a transit search.
An upstream search result is optional and must be explicitly supplied with its
method and scope. No Kepler-specific UERE profile is enabled by default.
"""

import argparse
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path
from statistics import median

import numpy as np
from astropy.io import fits

from unseen.evidence_engine import EvidenceReasoningEngine
from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence


METHOD_VERSION = "uere-mission-adapter-v0.2.0"

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _portable_path(path):
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return resolved.name


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_mast_product_metadata(search_record, filenames):
    if search_record is None:
        return {}, None
    search_record = Path(search_record)
    with search_record.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    products = {}
    query_records = []
    for search in document.get("searches", []):
        if str(search.get("mission", "")).upper() != "KEPLER":
            continue
        query_records.append({
            "mission": search.get("mission"),
            "target_query": search.get("target_query"),
            "filters": search.get("filters"),
        })
        for product in search.get("products", []):
            filename = product.get("productFilename")
            if filename:
                products.setdefault(filename, []).append(product)
    matched = {}
    for filename in filenames:
        rows = products.get(filename, [])
        if len(rows) != 1:
            raise ValueError(
                f"Expected one Kepler MAST search row for {filename!r}; found {len(rows)}."
            )
        row = rows[0]
        matched[filename] = {
            key: row.get(key)
            for key in (
                "obsid", "obs_id", "mission", "author", "sequence_number",
                "productFilename", "dataURI", "dataRights", "t_min", "t_max",
                "t_exptime", "size", "parent_obsid",
            )
            if key in row
        }
    record_info = {
        "path": _portable_path(search_record),
        "sha256": _sha256(search_record),
        "queries": query_records,
    }
    return matched, record_info


def _column_name(names, desired):
    lookup = {str(name).upper(): name for name in names}
    actual = lookup.get(desired.upper())
    if actual is None:
        raise ValueError(f"Kepler FITS product is missing required column {desired!r}.")
    return actual


def _read_product(path, flux_column="PDCSAP_FLUX"):
    path = Path(path)
    with fits.open(path, memmap=True) as hdus:
        table_hdu = next(
            (hdu for hdu in hdus[1:] if getattr(hdu, "data", None) is not None and getattr(hdu.data, "names", None)),
            None,
        )
        if table_hdu is None:
            raise ValueError(f"No binary-table light-curve extension found in {path}.")
        names = table_hdu.data.names
        time_col = _column_name(names, "TIME")
        flux_col = _column_name(names, flux_column)
        quality_name = next(
            (name for name in names if str(name).upper() in {"SAP_QUALITY", "QUALITY"}),
            None,
        )
        if quality_name is None:
            raise ValueError(f"Kepler FITS product {path} has no QUALITY or SAP_QUALITY column.")

        times = np.asarray(table_hdu.data[time_col], dtype=float)
        fluxes = np.asarray(table_hdu.data[flux_col], dtype=float)
        qualities = np.asarray(table_hdu.data[quality_name], dtype=np.int64)
        finite_time = np.isfinite(times)
        finite_flux = np.isfinite(fluxes) & (fluxes > 0)
        good = finite_time & finite_flux & (qualities == 0)
        all_diffs = np.diff(np.sort(times[finite_time]))
        all_diffs = all_diffs[np.isfinite(all_diffs) & (all_diffs > 0)]
        header_cadence = table_hdu.header.get("TIMEDEL", hdus[0].header.get("TIMEDEL"))
        if header_cadence is not None and math.isfinite(float(header_cadence)) and float(header_cadence) > 0:
            cadence = float(header_cadence)
        elif len(all_diffs):
            cadence = float(np.median(all_diffs))
        else:
            cadence = None
        header = dict(hdus[0].header)
        header.update({key: value for key, value in table_hdu.header.items() if key not in header})

        return {
            "path": _portable_path(path),
            "sha256": _sha256(path),
            "times": times[good].tolist(),
            "normalized_flux": (fluxes[good] / np.median(fluxes[good])).tolist() if np.any(good) else [],
            "total": int(len(times)),
            "usable": int(np.count_nonzero(good)),
            "cadence": cadence,
            "quarter": header.get("QUARTER"),
            "campaign": header.get("CAMPAIGN"),
            "data_release": header.get("DATA_REL"),
            "file_version": header.get("FILEVER"),
            "flux_column": str(flux_col),
            "quality_column": str(quality_name),
        }


def build_evidence_case(
    light_curve_files,
    target_id,
    *,
    flux_column="PDCSAP_FLUX",
    mast_search_record=None,
    candidate_present=None,
    search_scope=None,
    detection_method=None,
    comparison_group_id=None,
    scope_definition_id=None,
    comparison_target_id=None,
    comparison_crossmatch_method=None,
):
    """Build an EvidenceCase from one or more Kepler FITS light curves.

    ``candidate_present`` must only be supplied if a separate search has been
    run. A false value is not sufficient for an absence conclusion; UERE still
    requires a mission-specific validated profile.
    """
    paths = [Path(path) for path in light_curve_files]
    if not paths:
        raise ValueError("At least one Kepler light-curve FITS file is required.")
    if candidate_present is not None and not isinstance(candidate_present, bool):
        raise ValueError("candidate_present must be true, false, or null.")
    if candidate_present is not None and (not search_scope or not detection_method):
        raise ValueError("A supplied search result requires search_scope and detection_method.")

    products = [_read_product(path, flux_column=flux_column) for path in paths]
    archive_metadata, archive_record_info = _load_mast_product_metadata(
        mast_search_record,
        [Path(path).name for path in paths],
    )
    for product in products:
        filename = Path(product["path"]).name
        if filename in archive_metadata:
            product["mast_product"] = archive_metadata[filename]

    times = sorted(time for product in products for time in product["times"])
    fluxes = [flux for product in products for flux in product["normalized_flux"]]
    usable = sum(product["usable"] for product in products)
    total = sum(product["total"] for product in products)
    positive_diffs = [right - left for left, right in zip(times, times[1:]) if right > left]
    cadence_values = [product["cadence"] for product in products if product["cadence"] is not None]

    if not times or not fluxes or not cadence_values:
        raise ValueError("Kepler products contain no usable time, flux, or cadence measurements.")
    baseline_days = max(times) - min(times)
    cadence_days = float(median(cadence_values))
    largest_gap_days = max(positive_diffs) if positive_diffs else None
    center = float(np.median(fluxes))
    mad_sigma = float(1.4826 * np.median(np.abs(np.asarray(fluxes) - center)))
    observed_fraction = min(1.0, usable * cadence_days / baseline_days) if baseline_days > 0 else None

    signal = None
    if candidate_present is not None:
        signal = SignalEvidence(
            candidate_present=candidate_present,
            detection_method=detection_method,
            independent_validation=False,
            notes=["Search result was supplied by the caller; this adapter does not perform the search."],
        )

    group_id = comparison_group_id
    scope_id = scope_definition_id
    if bool(group_id) != bool(scope_id):
        raise ValueError("comparison_group_id and scope_definition_id must be supplied together.")
    if bool(comparison_target_id) != bool(comparison_crossmatch_method):
        raise ValueError("comparison_target_id and comparison_crossmatch_method must be supplied together.")

    observation = ObservationMetrics(
        observed_fraction=observed_fraction,
        relative_sensitivity=None,
        noise_level=mad_sigma,
        event_coverage=None,
        largest_gap_days=largest_gap_days,
        cadence_days=cadence_days,
        usable_observations=usable,
        total_observations=total,
        measurement_notes=[
            "observed_fraction is estimated as quality-zero cadence count times nominal cadence divided by elapsed data baseline; it is not transit-event coverage.",
            "noise_level is a robust MAD-based scatter of median-normalized flux and includes astrophysical variability not masked by this adapter.",
            "relative_sensitivity is unknown; no target-specific injection-recovery calibration is performed here.",
            "event_coverage is unknown because no event ephemeris or transit-window mask was supplied.",
            "largest_gap_days is calculated across the supplied cadence timestamps, including quarter boundaries.",
        ],
    )
    product_summaries = [
        {key: value for key, value in product.items() if key not in {"times", "normalized_flux"}}
        for product in products
    ]
    provenance = {
        "dataset_type": "real_kepler_light_curve_products",
        "target_id": str(target_id),
        "products": product_summaries,
        "quality_filter": "finite TIME, finite positive selected flux, and SAP_QUALITY/QUALITY == 0",
        "time_axis": "TIME in BKJD as stored in the Kepler archive product; interval metrics are computed in days.",
        "flux_column": flux_column,
        "metric_semantics": {
            "observed_fraction": "usable_cadence_count_times_nominal_cadence_divided_by_elapsed_time_baseline_estimate",
            "relative_sensitivity": "unknown_not_calibrated",
            "noise_level": "MAD_sigma_of_median_normalized_selected_flux_without_transit_mask",
            "event_coverage": "not_applicable_without_event_ephemeris",
            "largest_gap_days": "maximum_gap_between_quality_selected_cadence_timestamps_days",
            "cadence_days": "nominal_TIMEDEL_or_median_finite_cadence_spacing_days",
        },
    }
    if archive_record_info:
        provenance["mast_search_record"] = archive_record_info
    if group_id:
        provenance["comparison_group_id"] = group_id
        provenance["scope_definition_id"] = scope_id
    if comparison_target_id:
        provenance["comparison_target_id"] = comparison_target_id
        provenance["comparison_crossmatch_method"] = comparison_crossmatch_method

    return EvidenceCase(
        investigation_id=f"KEPLER-{target_id}-LIGHTCURVE",
        target_id=str(target_id),
        mission="KEPLER",
        instrument="Kepler Photometer",
        observation=observation,
        signal=signal,
        search_scope=search_scope or (
            "Descriptive scope: supplied Kepler light-curve products for this target; "
            "no separate periodic-signal search result is encoded."
        ),
        provenance=provenance,
        method_version=METHOD_VERSION,
    )


def to_record(case):
    """Serialize one case using the standardized ingestion record shape."""
    record = asdict(case)
    comparison_group_id = case.provenance.get("comparison_group_id")
    if comparison_group_id:
        record["comparison_group_id"] = comparison_group_id
    return record


def _parse_candidate(value):
    if value == "unknown":
        return None
    return value == "detected"


def main():
    parser = argparse.ArgumentParser(description="Create standardized UERE evidence from Kepler FITS light curves.")
    parser.add_argument("--light-curve", nargs="+", required=True, help="One or more official Kepler light-curve FITS files.")
    parser.add_argument("--target-id", required=True, help="KIC identifier or another documented target identifier.")
    parser.add_argument("--flux-column", default="PDCSAP_FLUX", choices=["PDCSAP_FLUX", "SAP_FLUX"])
    parser.add_argument("--mast-search-record", default=None, help="Optional JSON archive-query record used to join product IDs and URIs.")
    parser.add_argument("--candidate", choices=["detected", "not_detected", "unknown"], default="unknown")
    parser.add_argument("--search-scope", default=None)
    parser.add_argument("--detection-method", default=None)
    parser.add_argument("--comparison-group-id", default=None)
    parser.add_argument("--scope-definition-id", default=None)
    parser.add_argument("--comparison-target-id", default=None)
    parser.add_argument("--comparison-crossmatch-method", default=None)
    parser.add_argument("--output", default="kepler_evidence_record.json")
    args = parser.parse_args()

    case = build_evidence_case(
        args.light_curve,
        args.target_id,
        flux_column=args.flux_column,
        mast_search_record=args.mast_search_record,
        candidate_present=_parse_candidate(args.candidate),
        search_scope=args.search_scope,
        detection_method=args.detection_method,
        comparison_group_id=args.comparison_group_id,
        scope_definition_id=args.scope_definition_id,
        comparison_target_id=args.comparison_target_id,
        comparison_crossmatch_method=args.comparison_crossmatch_method,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump({"observations": [to_record(case)]}, handle, indent=2)
    assessment = EvidenceReasoningEngine().assess(case)
    print(f"Standardized Kepler evidence saved to {output}")
    print(f"Assessment status: {assessment.signal_status}; observation quality: {assessment.observation_quality}")
    print("No Kepler-specific thresholds are applied by default.")


if __name__ == "__main__":
    main()
