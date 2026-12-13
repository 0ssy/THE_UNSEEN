"""Adapter for Gaia DR3 epoch-photometry CSV exports.

The expected long-form CSV columns are those in Gaia DR3 epoch-photometry
serialization: source_id, band, time, flux, flux_error, and
rejected_by_photometry. Gaia's sparse scanning-law samples are summarized as
photometric time-series evidence, not treated as TESS/Kepler transit-search
coverage or sensitivity.
"""

import argparse
import csv
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path
from statistics import median

import numpy as np

from unseen.evidence_engine import EvidenceReasoningEngine
from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence


METHOD_VERSION = "uere-mission-adapter-v0.3.0"
_ALLOWED_BANDS = {"G", "BP", "RP"}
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


def _bool_value(value, *, field_name):
    normalized = str(value).strip().lower()
    if normalized in {"true", "1", "yes", "t"}:
        return True
    if normalized in {"false", "0", "no", "f", ""}:
        return False
    raise ValueError(f"Cannot parse boolean value {value!r} in {field_name}.")


def build_evidence_case(
    epoch_photometry_csv,
    source_id,
    *,
    band="G",
    candidate_present=None,
    search_scope=None,
    detection_method=None,
    comparison_group_id=None,
    scope_definition_id=None,
    comparison_target_id=None,
    comparison_crossmatch_method=None,
    source_manifest_json=None,
):
    """Build a UERE case from one source and one Gaia DR3 photometric band.

    By default no variability/transit search result is claimed. If
    ``candidate_present`` is supplied, the caller must also identify the exact
    search scope and method that generated it.
    """
    band = str(band).upper()
    if band not in _ALLOWED_BANDS:
        raise ValueError(f"band must be one of {sorted(_ALLOWED_BANDS)}.")
    if candidate_present is not None and not isinstance(candidate_present, bool):
        raise ValueError("candidate_present must be true, false, or null.")
    if candidate_present is not None and (not search_scope or not detection_method):
        raise ValueError("A supplied search result requires search_scope and detection_method.")

    expected_source = str(source_id)
    total = 0
    usable_times = []
    normalized_fluxes = []
    solution_ids = set()
    rejected_by_photometry = 0
    noisy_data_flag_rows = 0
    noisy_data_flag_count = 0

    with open(epoch_photometry_csv, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "band", "time", "flux", "flux_error", "rejected_by_photometry"}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Gaia epoch-photometry CSV is missing columns: {sorted(missing)}")

        for row in reader:
            if str(row.get("source_id", "")).strip() != expected_source:
                continue
            if str(row.get("band", "")).strip().upper() != band:
                continue
            total += 1
            if row.get("solution_id"):
                solution_ids.add(str(row["solution_id"]).strip())
            if "photometry_flag_noisy_data" in row:
                noisy_data_flag_rows += 1
                if _bool_value(
                    row["photometry_flag_noisy_data"],
                    field_name="photometry_flag_noisy_data",
                ):
                    noisy_data_flag_count += 1
            if _bool_value(row["rejected_by_photometry"], field_name="rejected_by_photometry"):
                rejected_by_photometry += 1
                continue
            try:
                time_value = float(row["time"])
                flux_value = float(row["flux"])
                error_value = float(row["flux_error"])
            except (TypeError, ValueError):
                continue
            if not all(math.isfinite(value) for value in (time_value, flux_value, error_value)):
                continue
            if flux_value <= 0 or error_value <= 0:
                continue
            usable_times.append(time_value)
            normalized_fluxes.append(flux_value)

    if total == 0:
        raise ValueError(f"No Gaia DR3 rows found for source_id={expected_source!r}, band={band}.")
    if len(usable_times) < 2:
        raise ValueError("At least two valid per-transit measurements are required for cadence and gap metrics.")

    ordered = sorted(zip(usable_times, normalized_fluxes), key=lambda item: item[0])
    times = [item[0] for item in ordered]
    fluxes = np.asarray([item[1] for item in ordered], dtype=float)
    differences = [right - left for left, right in zip(times, times[1:]) if right > left]
    if not differences:
        raise ValueError("Gaia measurement times must include at least one positive interval.")
    cadence_days = float(median(differences))
    largest_gap_days = max(differences)
    normalized = fluxes / float(np.median(fluxes))
    flux_center = float(np.median(normalized))
    noise_level = float(1.4826 * np.median(np.abs(normalized - flux_center)))

    if bool(comparison_group_id) != bool(scope_definition_id):
        raise ValueError("comparison_group_id and scope_definition_id must be supplied together.")
    if bool(comparison_target_id) != bool(comparison_crossmatch_method):
        raise ValueError("comparison_target_id and comparison_crossmatch_method must be supplied together.")

    signal = None
    if candidate_present is not None:
        signal = SignalEvidence(
            candidate_present=candidate_present,
            detection_method=detection_method,
            independent_validation=False,
            notes=["Search result was supplied by the caller; this adapter does not run a variability or transit search."],
        )

    provenance = {
        "dataset_type": "real_gaia_dr3_epoch_photometry",
        "source_file": _portable_path(epoch_photometry_csv),
        "source_file_sha256": _sha256(epoch_photometry_csv),
        "source_id": expected_source,
        "solution_ids": sorted(solution_ids),
        "data_release": "Gaia DR3",
        "photometric_band": band,
        "flux_unit_in_source_product": "electron s-1",
        "time_axis": "Gaia DR3 BJD (TCB) days from 2010-01-01T00:00:00 reference epoch, as supplied by the archive export.",
        "quality_filter": (
            "rejected_by_photometry == false; Gaia DR3 epoch_photometry has no whole-transit "
            "photometry-rejection field, so the Gaia DR3 TAP fetcher sets this false and retains "
            "photometry_flag_noisy_data as a separate quality indicator; finite time, "
            "positive finite flux, and positive finite flux_error"
        ),
        "total_band_rows": total,
        "usable_rows": len(times),
        "rows_rejected_by_photometry": rejected_by_photometry,
        "photometry_flag_noisy_data_count": (
            noisy_data_flag_count if noisy_data_flag_rows else None
        ),
        "photometry_flag_noisy_data_fraction": (
            float(noisy_data_flag_count / noisy_data_flag_rows)
            if noisy_data_flag_rows else None
        ),
        "variability_processing_flags": "retained as provenance only; not used as an exclusion because this adapter does not preselect on variability outcome.",
        "metric_semantics": {
            "observed_fraction": "not_defined_without_target_specific_expected_scanning_opportunities",
            "relative_sensitivity": "unknown_not_calibrated",
            "noise_level": "MAD_sigma_of_median_normalized_per_transit_flux_in_selected_band",
            "event_coverage": "not_applicable_without_event_ephemeris_and_detection_search",
            "largest_gap_days": "maximum_gap_between_usable_Gaia_transit_epoch_times_days",
            "cadence_days": "median_gap_between_usable_Gaia_transit_epoch_times_days",
        },
        "scope_definition_id": "gaia-dr3-per-transit-photometric-variability-monitoring-v1",
    }
    if source_manifest_json is not None:
        manifest_path = Path(source_manifest_json)
        with manifest_path.open("r", encoding="utf-8") as handle:
            source_manifest = json.load(handle)
        manifest_source = str(source_manifest.get("source_metadata", {}).get("source_id", ""))
        if manifest_source != expected_source:
            raise ValueError(
                "Gaia source manifest source_id does not match the requested source_id."
            )
        manifest_csv_hash = source_manifest.get("csv_sha256")
        if manifest_csv_hash and manifest_csv_hash != provenance["source_file_sha256"]:
            raise ValueError(
                "Gaia source manifest CSV hash does not match the supplied epoch-photometry CSV."
            )
        source_metadata = source_manifest.get("source_metadata", {})
        provenance.update({
            "source_manifest_file": _portable_path(manifest_path),
            "source_manifest_sha256": _sha256(manifest_path),
            "archive_service": source_manifest.get("data_provider"),
            "archive_tap_url": source_manifest.get("tap_url"),
            "source_table": source_manifest.get("source_table"),
            "reference_table": source_manifest.get("reference_table"),
            "source_table_doi": source_manifest.get("source_table_doi"),
            "source_table_license": source_manifest.get("source_table_license"),
            "source_selection_protocol": source_manifest.get("source_selection_protocol"),
            "source_query_sha256": source_manifest.get("source_query_sha256"),
            "source_retrieved_at_utc": source_manifest.get("retrieved_at_utc"),
            "reference_period_days": source_metadata.get("reference_period_days"),
            "reference_period_error_days": source_metadata.get("reference_period_error_days"),
            "reference_classification": source_metadata.get("reference_classification"),
            "reference_peak_to_peak_g_mag": source_metadata.get("reference_peak_to_peak_g_mag"),
            "reference_num_clean_epochs_g": source_metadata.get("num_clean_epochs_g"),
            "quality_flag_mapping": source_manifest.get("quality_flag_mapping"),
        })

    if comparison_group_id:
        provenance["comparison_group_id"] = comparison_group_id
        provenance["scope_definition_id"] = scope_definition_id
    if comparison_target_id:
        provenance["comparison_target_id"] = comparison_target_id
        provenance["comparison_crossmatch_method"] = comparison_crossmatch_method

    observation = ObservationMetrics(
        observed_fraction=None,
        relative_sensitivity=None,
        noise_level=noise_level,
        event_coverage=None,
        largest_gap_days=largest_gap_days,
        cadence_days=cadence_days,
        usable_observations=len(times),
        total_observations=total,
        measurement_notes=[
            "Gaia epoch photometry is sparse and scanning-law driven; no fraction of a planned continuous observing window is inferred.",
            "The flux scatter is a per-transit photometric variability descriptor, not transit-search noise or a calibrated detection threshold.",
            "No transit-event coverage or relative sensitivity is calculated.",
            "No candidate or non-detection is asserted unless a caller supplies a documented separate search result.",
        ],
    )

    return EvidenceCase(
        investigation_id=f"GAIA-DR3-{expected_source}-{band}-EPOCHPHOT",
        target_id=expected_source,
        mission="GAIA",
        instrument=f"Gaia DR3 {band}-band epoch photometry",
        observation=observation,
        signal=signal,
        search_scope=search_scope or (
            f"Descriptive scope: Gaia DR3 per-transit {band}-band photometry for source_id {expected_source}; "
            "no periodic-transit-search result is encoded."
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
    parser = argparse.ArgumentParser(description="Create standardized UERE evidence from Gaia DR3 epoch-photometry CSV.")
    parser.add_argument("--epoch-photometry", required=True, help="Long-form Gaia DR3 epoch-photometry CSV export.")
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--band", choices=sorted(_ALLOWED_BANDS), default="G")
    parser.add_argument("--candidate", choices=["detected", "not_detected", "unknown"], default="unknown")
    parser.add_argument("--search-scope", default=None)
    parser.add_argument("--detection-method", default=None)
    parser.add_argument("--comparison-group-id", default=None)
    parser.add_argument("--scope-definition-id", default=None)
    parser.add_argument("--comparison-target-id", default=None)
    parser.add_argument("--comparison-crossmatch-method", default=None)
    parser.add_argument("--source-manifest", default=None, help="Optional Gaia@AIP source-query/provenance JSON.")
    parser.add_argument("--output", default="gaia_evidence_record.json")
    args = parser.parse_args()

    case = build_evidence_case(
        args.epoch_photometry,
        args.source_id,
        band=args.band,
        candidate_present=_parse_candidate(args.candidate),
        search_scope=args.search_scope,
        detection_method=args.detection_method,
        comparison_group_id=args.comparison_group_id,
        scope_definition_id=args.scope_definition_id,
        comparison_target_id=args.comparison_target_id,
        comparison_crossmatch_method=args.comparison_crossmatch_method,
        source_manifest_json=args.source_manifest,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump({"observations": [to_record(case)]}, handle, indent=2)
    assessment = EvidenceReasoningEngine().assess(case)
    print(f"Standardized Gaia DR3 evidence saved to {output}")
    print(f"Assessment status: {assessment.signal_status}; observation quality: {assessment.observation_quality}")
    print("Gaia epoch photometry is described as sparse-band photometric monitoring, not a TESS/Kepler transit-search substitute.")
    print("No Gaia-specific thresholds are applied by default.")


if __name__ == "__main__":
    main()
