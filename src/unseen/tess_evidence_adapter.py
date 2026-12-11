"""Convert the existing five-sector TESS SPOC pilot into standardized UERE evidence.

This adapter consumes existing processed light curves and validation outputs. It
is not a new transit search and does not claim independent candidate validation.
"""

import csv
import hashlib
import json
import math
import re
from dataclasses import asdict
from pathlib import Path
from statistics import median

from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence
from unseen.evidence_engine import EvidenceReasoningEngine


PROJECT_ROOT = Path(__file__).resolve().parents[2]
VALIDATION_DIR = PROJECT_ROOT / "data" / "processed" / "tess_master_validation"
SUMMARY_FILE = VALIDATION_DIR / "master_validation_summary.json"
EVENT_FILE = VALIDATION_DIR / "master_transit_event_measurements.csv"
MANIFEST_FILE = PROJECT_ROOT / "data" / "processed" / "tess" / "tess_preprocessing_manifest.json"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "tess"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "uere"
MAST_SEARCH_FILE = PROJECT_ROOT / "data" / "raw" / "TIC_25155310_mast_search.csv"
RAW_PROVENANCE_FILE = PROJECT_ROOT / "data" / "raw" / "TIC_25155310_provenance.json"


def _load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_event_measurements(event_file, expected_count):
    """Check the existing event CSV against the master summary."""
    total_rows = 0
    measurable_rows = 0
    with open(event_file, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {
            "sector", "event_number", "transit_centre_btjd",
            "estimated_coverage_fraction", "event_depth_percent",
            "event_depth_measurable",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Event CSV is missing columns: {sorted(missing)}")
        for row in reader:
            total_rows += 1
            if row["event_depth_measurable"].strip().lower() == "true":
                measurable_rows += 1

    if measurable_rows != expected_count:
        raise ValueError(
            "CSV measurable-event count ({}) does not match master summary ({})".format(
                measurable_rows, expected_count
            )
        )
    return {
        "event_csv_rows": total_rows,
        "measurable_event_rows": measurable_rows,
        "count_matches_master_summary": True,
    }


def _read_selected_times(processed_files):
    times = []
    for path in processed_files:
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {"time", "usable_for_initial_analysis"}
            missing = required.difference(reader.fieldnames or [])
            if missing:
                raise ValueError(f"Processed TESS CSV {path} missing columns: {sorted(missing)}")
            for row in reader:
                if row["usable_for_initial_analysis"].strip().lower() != "true":
                    continue
                try:
                    value = float(row["time"])
                except (TypeError, ValueError):
                    continue
                if math.isfinite(value):
                    times.append(value)
    return sorted(times)


def _time_diagnostics(times):
    if len(times) < 2:
        return None, None
    differences = [right - left for left, right in zip(times, times[1:]) if right > left]
    if not differences:
        return None, None
    return median(differences), max(differences)


def _load_mast_products(search_file, manifest):
    """Join the downloaded MAST product table to processed sector files."""
    with open(search_file, "r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    products = []
    for item in manifest:
        manifest_filename = item.get("source_file") or item.get("processed_file", "")
        sector_match = re.search(r"_sector_(\d+)_", manifest_filename)
        if not sector_match:
            raise ValueError(f"Cannot identify TESS sector from manifest filename {manifest_filename!r}.")
        sector = int(sector_match.group(1))
        matches = [row for row in rows if f"-s{sector:04d}-" in row.get("productFilename", "")]
        if len(matches) != 1:
            raise ValueError(f"Expected one MAST LC product for sector {sector}; found {len(matches)}.")
        row = matches[0]
        products.append({
            "sector": sector,
            "obs_id": row.get("obs_id"),
            "parent_obsid": row.get("parent_obsid"),
            "product_filename": row.get("productFilename"),
            "data_uri": row.get("dataURI"),
            "author": row.get("author"),
            "mission": row.get("mission"),
            "data_rights": row.get("dataRights_products") or row.get("dataRights"),
            "calibration_level": row.get("calib_level_products"),
            "exposure_seconds": float(row["exptime"]),
            "time_start_mjd": float(row["t_min"]),
            "time_end_mjd": float(row["t_max"]),
        })
    return products


def build_evidence_case(
    summary_file=SUMMARY_FILE,
    event_file=EVENT_FILE,
    manifest_file=MANIFEST_FILE,
    processed_dir=PROCESSED_DIR,
    mast_search_file=MAST_SEARCH_FILE,
    raw_provenance_file=RAW_PROVENANCE_FILE,
):
    summary = _load_json(summary_file)
    manifest = _load_json(manifest_file)
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("TESS preprocessing manifest must be a non-empty list.")

    expected_count = summary["event_coverage"]["measurable_event_depths"]
    csv_check = inspect_event_measurements(event_file, expected_count)
    processed_files = [Path(processed_dir) / item["processed_file"] for item in manifest]
    missing_files = [str(path) for path in processed_files if not path.exists()]
    if missing_files:
        raise FileNotFoundError(f"Processed TESS files are missing: {missing_files}")
    mast_products = _load_mast_products(mast_search_file, manifest)

    times = _read_selected_times(processed_files)
    cadence_days, largest_gap_days = _time_diagnostics(times)
    if not times or cadence_days is None:
        raise ValueError("Cannot derive cadence and gap diagnostics from selected TESS timestamps.")

    candidate = summary["candidate"]
    data = summary["data"]
    coverage = summary["event_coverage"]
    variability = summary["out_of_transit_variability"]
    predicted = int(coverage["predicted_events_across_sector_time_ranges"])
    fully_covered = int(coverage["fully_covered_events"])
    if predicted <= 0:
        raise ValueError("Predicted event count must be positive.")

    usable = int(data["usable_cadences"])
    baseline_days = float(data["time_baseline_days"])
    observed_fraction = min(1.0, (usable * cadence_days) / baseline_days)
    noise = float(variability["robust_scatter"])
    if noise < 0:
        raise ValueError("Out-of-transit scatter cannot be negative.")

    depth_percent = summary["blind_search_depth_uncertainty_unit_audit"].get(
        "original_transit_depth_percent"
    )
    depth_fraction = None if depth_percent is None else float(depth_percent) / 100.0

    measurement_notes = [
        f"event_coverage is fully covered predicted transit events ({fully_covered}/{predicted}), not cadence coverage.",
        "observed_fraction estimates usable exposure as selected cadence count times median cadence divided by elapsed baseline; it is not a planned-window or transit-event coverage fraction.",
        f"out_of_transit robust scatter is {noise:.8f} in normalized relative-flux units.",
        "relative_sensitivity is unknown; no calibrated injection-recovery sensitivity value is joined by this adapter.",
        f"the event CSV contains {csv_check['event_csv_rows']} rows, of which {csv_check['measurable_event_rows']} have measurable depths.",
        "largest_gap_days is calculated across selected timestamps, including gaps between sectors.",
    ]

    observation = ObservationMetrics(
        observed_fraction=observed_fraction,
        relative_sensitivity=None,
        noise_level=noise,
        event_coverage=fully_covered / predicted,
        largest_gap_days=largest_gap_days,
        cadence_days=cadence_days,
        usable_observations=usable,
        total_observations=sum(int(item["total_cadences"]) for item in manifest),
        measurement_notes=measurement_notes,
    )
    signal = SignalEvidence(
        candidate_present=True,
        period_days=float(candidate["period_days"]),
        depth_fraction=depth_fraction,
        duration_hours=float(candidate["duration_hours"]),
        detection_method="Existing blind BLS search and master candidate diagnostics",
        independent_validation=False,
        notes=[
            "Candidate parameters originated from the blind search.",
            "Master diagnostics are not independent of candidate selection.",
            "No formal false-alarm probability was calculated.",
            "No independent planet confirmation is claimed.",
        ],
    )

    provenance = {
        "dataset_type": "real_tess_processed_observation",
        "source_summary": str(Path(summary_file).relative_to(PROJECT_ROOT)),
        "source_event_measurements": str(Path(event_file).relative_to(PROJECT_ROOT)),
        "source_preprocessing_manifest": str(Path(manifest_file).relative_to(PROJECT_ROOT)),
        "processed_light_curve_files": [str(path.relative_to(PROJECT_ROOT)) for path in processed_files],
        "source_file_checksums_sha256": {
            str(Path(path).relative_to(PROJECT_ROOT)): _sha256(path)
            for path in [summary_file, event_file, manifest_file, mast_search_file, raw_provenance_file, *processed_files]
        },
        "mast_search_file": str(Path(mast_search_file).relative_to(PROJECT_ROOT)),
        "mast_search_sha256": _sha256(mast_search_file),
        "source_provenance_file": str(Path(raw_provenance_file).relative_to(PROJECT_ROOT)),
        "source_provenance_sha256": _sha256(raw_provenance_file),
        "archive_products": mast_products,
        "target_id": "TIC 25155310",
        "instrument_product": "TESS SPOC PDCSAP-derived processed light curves joined to public MAST light-curve products by sector and product filename.",
        "quality_filter": sorted({item["quality_filter"] for item in manifest}),
        "normalization": sorted({item["normalization"] for item in manifest}),
        "sector_count": int(data["sector_count"]),
        "time_baseline_days": baseline_days,
        "measurable_event_depths": int(coverage["measurable_event_depths"]),
        "median_event_depth_percent": summary["event_depth_consistency"]["median_event_depth_percent"],
        "robust_event_depth_scatter_percentage_points": summary["event_depth_consistency"]["robust_event_depth_scatter_percentage_points"],
        "source_limitations": summary.get("limitations", []),
        "csv_integrity_check": csv_check,
        "metric_semantics": {
            "observed_fraction": "usable_cadence_count_times_median_cadence_divided_by_elapsed_time_baseline_estimate",
            "relative_sensitivity": "unknown_not_calibrated",
            "noise_level": "robust_scatter_of_normalized_relative_flux_out_of_transit",
            "event_coverage": "fully_covered_predicted_transit_events_fraction",
            "largest_gap_days": "maximum_gap_between_selected_usable_cadence_timestamps_including_sector_boundaries",
            "cadence_days": "median_gap_between_selected_usable_cadence_timestamps_days",
        },
        "scope_definition_id": "tess-blind-transit-search-5sector-pilot-v1",
    }

    return EvidenceCase(
        investigation_id="TESS-TIC25155310-CANDIDATE01",
        target_id="TIC 25155310",
        mission="TESS",
        instrument="TESS SPOC",
        observation=observation,
        signal=signal,
        search_scope=(
            "Existing blind periodic transit-like signal search over 0.5 to 13 days "
            "using five available TESS sectors for TIC 25155310."
        ),
        provenance=provenance,
        method_version="uere-mission-adapter-v0.2.0",
    )


def main():
    summary = _load_json(SUMMARY_FILE)
    csv_check = inspect_event_measurements(
        EVENT_FILE, summary["event_coverage"]["measurable_event_depths"]
    )
    case = build_evidence_case()
    assessment = EvidenceReasoningEngine().assess(case)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    record_path = OUTPUT_DIR / "tess_candidate_evidence_record.json"
    with open(record_path, "w", encoding="utf-8") as handle:
        json.dump({"observations": [asdict(case)]}, handle, indent=2)

    assessment_path = OUTPUT_DIR / "tess_candidate_evidence_assessment.json"
    with open(assessment_path, "w", encoding="utf-8") as handle:
        json.dump(assessment.to_dict(), handle, indent=2)

    print("TESS evidence case:", case.investigation_id)
    print("Usable / total cadences:", case.observation.usable_observations, "/", case.observation.total_observations)
    print("Estimated usable exposure fraction:", case.observation.observed_fraction)
    print("Median cadence (days):", case.observation.cadence_days)
    print("Largest gap (days):", case.observation.largest_gap_days)
    print("Event coverage:", case.observation.event_coverage)
    print("Out-of-transit scatter:", case.observation.noise_level)
    print("Relative sensitivity: unknown (not calibrated)")
    print("Candidate is a pipeline candidate; no independent confirmation claimed.")
    print("Event CSV integrity check:", csv_check)
    print("Standardized evidence:", record_path)
    print("UERE assessment:", assessment_path)


if __name__ == "__main__":
    main()
