"""Adapter for official TESS SPOC light-curve FITS products.

This adapter summarizes supplied archive light curves. It does not perform a
transit search, calibrate sensitivity, or confirm a candidate.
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
from unseen.evidence_models import EvidenceCase, ObservationMetrics


METHOD_VERSION = "uere-mission-adapter-v0.1.0"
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


def _column_name(names, desired):
    lookup = {str(name).upper(): name for name in names}
    actual = lookup.get(desired.upper())
    if actual is None:
        raise ValueError(f"TESS FITS product is missing required column {desired!r}.")
    return actual


def _load_mast_product_metadata(search_record, filenames):
    if search_record is None:
        return {}, None
    search_record = Path(search_record)
    with search_record.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    products = {}
    query_records = []
    for search in document.get("searches", []):
        if str(search.get("mission", "")).upper() != "TESS":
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
                f"Expected one TESS MAST search row for {filename!r}; found {len(rows)}."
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
        quality_col = next(
            (name for name in names if str(name).upper() in {"QUALITY", "SAP_QUALITY"}),
            None,
        )
        if quality_col is None:
            raise ValueError(f"TESS FITS product {path} has no QUALITY or SAP_QUALITY column.")

        times = np.asarray(table_hdu.data[time_col], dtype=float)
        fluxes = np.asarray(table_hdu.data[flux_col], dtype=float)
        qualities = np.asarray(table_hdu.data[quality_col], dtype=np.int64)
        good = np.isfinite(times) & np.isfinite(fluxes) & (fluxes > 0) & (qualities == 0)
        finite_times = times[np.isfinite(times)]
        diffs = np.diff(np.sort(finite_times))
        diffs = diffs[np.isfinite(diffs) & (diffs > 0)]
        header = dict(hdus[0].header)
        header.update({key: value for key, value in table_hdu.header.items() if key not in header})
        header_cadence = header.get("TIMEDEL")
        if header_cadence is not None and math.isfinite(float(header_cadence)) and float(header_cadence) > 0:
            cadence = float(header_cadence)
        elif len(diffs):
            cadence = float(np.median(diffs))
        else:
            cadence = None
        if np.any(good):
            selected_flux = fluxes[good]
            normalized_flux = selected_flux / float(np.median(selected_flux))
        else:
            normalized_flux = np.asarray([], dtype=float)
        time_reference = float(header.get("BJDREFI", 0.0)) + float(header.get("BJDREFF", 0.0))

        return {
            "path": _portable_path(path),
            "sha256": _sha256(path),
            "target_name": header.get("OBJECT"),
            "tic_id": header.get("TICID"),
            "sector": header.get("SECTOR"),
            "data_release": header.get("DATA_REL"),
            "file_version": header.get("FILEVER"),
            "processing_version": header.get("PROCVER"),
            "time_reference_bjd": time_reference,
            "time_unit": header.get("TIMEUNIT", "d"),
            "flux_column": str(flux_col),
            "quality_column": str(quality_col),
            "times": times[good].tolist(),
            "normalized_flux": normalized_flux.tolist(),
            "total": int(len(times)),
            "usable": int(np.count_nonzero(good)),
            "cadence": cadence,
        }


def build_evidence_case(
    light_curve_files,
    target_id,
    *,
    flux_column="PDCSAP_FLUX",
    mast_search_record=None,
    search_scope=None,
    comparison_group_id=None,
    scope_definition_id=None,
    comparison_target_id=None,
    comparison_crossmatch_method=None,
):
    """Build descriptive UERE evidence from one or more TESS SPOC FITS files."""
    paths = [Path(path) for path in light_curve_files]
    if not paths:
        raise ValueError("At least one TESS light-curve FITS file is required.")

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
    cadence_values = [product["cadence"] for product in products if product["cadence"] is not None]
    if not times or not fluxes or not cadence_values:
        raise ValueError("TESS products contain no usable time, flux, or cadence measurements.")

    differences = [right - left for left, right in zip(times, times[1:]) if right > left]
    if not differences:
        raise ValueError("TESS products contain no positive timestamp intervals.")
    baseline_days = max(times) - min(times)
    cadence_days = float(median(cadence_values))
    largest_gap_days = max(differences)
    normalized = np.asarray(fluxes, dtype=float)
    center = float(np.median(normalized))
    mad_sigma = float(1.4826 * np.median(np.abs(normalized - center)))
    observed_fraction = min(1.0, usable * cadence_days / baseline_days) if baseline_days > 0 else None

    if bool(comparison_group_id) != bool(scope_definition_id):
        raise ValueError("comparison_group_id and scope_definition_id must be supplied together.")
    if bool(comparison_target_id) != bool(comparison_crossmatch_method):
        raise ValueError("comparison_target_id and comparison_crossmatch_method must be supplied together.")

    measurement_notes = [
        "observed_fraction estimates usable exposure as quality-zero cadence count times nominal cadence divided by elapsed baseline; it is not a planned-window or transit-event coverage fraction.",
        "noise_level is MAD-based scatter of per-product median-normalized PDCSAP flux; transits are not masked and this is not a calibrated detection threshold.",
        "relative_sensitivity is unknown; this adapter does not perform target-specific injection-recovery calibration.",
        "event_coverage is unknown because no event ephemeris or search mask was supplied.",
        "largest_gap_days is calculated across selected timestamps, including gaps between supplied sectors.",
        "QUALITY == 0 is a documented adapter filter, not a universal TESS quality rule.",
    ]
    observation = ObservationMetrics(
        observed_fraction=observed_fraction,
        relative_sensitivity=None,
        noise_level=mad_sigma,
        event_coverage=None,
        largest_gap_days=largest_gap_days,
        cadence_days=cadence_days,
        usable_observations=usable,
        total_observations=total,
        measurement_notes=measurement_notes,
    )

    product_summaries = [
        {key: value for key, value in product.items() if key not in {"times", "normalized_flux"}}
        for product in products
    ]
    provenance = {
        "dataset_type": "real_tess_spoc_light_curve_products",
        "target_id": str(target_id),
        "products": product_summaries,
        "quality_filter": "finite TIME, finite positive selected flux, and QUALITY/SAP_QUALITY == 0",
        "time_axis": "TIME values are retained as stored in TESS BTJD FITS products; BJDREFI/BJDREFF are recorded per product; interval metrics are in days.",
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
    if comparison_group_id:
        provenance["comparison_group_id"] = comparison_group_id
        provenance["scope_definition_id"] = scope_definition_id
    if comparison_target_id:
        provenance["comparison_target_id"] = comparison_target_id
        provenance["comparison_crossmatch_method"] = comparison_crossmatch_method

    case = EvidenceCase(
        investigation_id=f"TESS-{target_id}-ARCHIVE-LIGHTCURVE",
        target_id=str(target_id),
        mission="TESS",
        instrument="TESS SPOC",
        observation=observation,
        signal=None,
        search_scope=search_scope or (
            "Descriptive scope: supplied TESS SPOC light-curve products for this target; "
            "no separate periodic-signal search result is encoded."
        ),
        provenance=provenance,
        method_version=METHOD_VERSION,
    )
    case.validate()
    return case


def to_record(case):
    record = asdict(case)
    comparison_group_id = case.provenance.get("comparison_group_id")
    if comparison_group_id:
        record["comparison_group_id"] = comparison_group_id
    return record


def main():
    parser = argparse.ArgumentParser(description="Create standardized UERE evidence from TESS SPOC FITS light curves.")
    parser.add_argument("--light-curve", nargs="+", required=True, help="One or more TESS SPOC light-curve FITS files.")
    parser.add_argument("--target-id", required=True, help="TIC identifier or another documented target identifier.")
    parser.add_argument("--flux-column", default="PDCSAP_FLUX", choices=["PDCSAP_FLUX", "SAP_FLUX"])
    parser.add_argument("--mast-search-record", default=None, help="Optional JSON archive-query record used to join product IDs and URIs.")
    parser.add_argument("--search-scope", default=None)
    parser.add_argument("--comparison-group-id", default=None)
    parser.add_argument("--scope-definition-id", default=None)
    parser.add_argument("--comparison-target-id", default=None)
    parser.add_argument("--comparison-crossmatch-method", default=None)
    parser.add_argument("--output", default="tess_archive_evidence_record.json")
    args = parser.parse_args()

    case = build_evidence_case(
        args.light_curve,
        args.target_id,
        flux_column=args.flux_column,
        mast_search_record=args.mast_search_record,
        search_scope=args.search_scope,
        comparison_group_id=args.comparison_group_id,
        scope_definition_id=args.scope_definition_id,
        comparison_target_id=args.comparison_target_id,
        comparison_crossmatch_method=args.comparison_crossmatch_method,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"observations": [to_record(case)]}, indent=2) + "\n", encoding="utf-8")
    assessment = EvidenceReasoningEngine().assess(case)
    print(f"TESS archive evidence saved to {output}")
    print(f"Usable / total cadences: {case.observation.usable_observations} / {case.observation.total_observations}")
    print(f"Estimated usable exposure fraction: {case.observation.observed_fraction}")
    print(f"Median nominal cadence (days): {case.observation.cadence_days}")
    print(f"Largest gap (days): {case.observation.largest_gap_days}")
    print(f"Relative sensitivity: unknown; no detection result or candidate is encoded")
    print(f"Assessment: {assessment.signal_status}; observation quality: {assessment.observation_quality}")


if __name__ == "__main__":
    main()
