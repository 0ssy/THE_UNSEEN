"""Preprocess multiple TESS light-curve CSV products into a cohort manifest."""

import argparse
import hashlib
import json
import platform
import re
from pathlib import Path

import numpy as np
import pandas as pd


PREPROCESSOR_VERSION = "tess-cohort-preprocessor-0.1.0"


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_identifier(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    value = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError(
            f"{field_name} may contain only letters, numbers, underscores and hyphens."
        )
    return value


def _required_text(mapping, key, context):
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}.{key} must be a non-empty string.")
    return value.strip()


def _load_manifest(path):
    path = Path(path).resolve()
    try:
        raw = path.read_bytes()
        manifest = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read cohort source manifest: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError("Source manifest must be a JSON object.")
    if manifest.get("schema_version") != "1.0":
        raise ValueError("Source manifest schema_version must be '1.0'.")
    cohort_id = _required_text(manifest, "cohort_id", "manifest")
    observations = manifest.get("observations")
    if not isinstance(observations, list):
        raise ValueError("manifest.observations must be a list.")
    unavailable_targets = manifest.get("unavailable_targets", [])
    download_errors = manifest.get("download_errors", [])
    if not isinstance(unavailable_targets, list) or not isinstance(download_errors, list):
        raise ValueError("unavailable_targets and download_errors must be lists when present.")
    if any(not isinstance(item, dict) for item in unavailable_targets + download_errors):
        raise ValueError("unavailable_targets and download_errors entries must be JSON objects.")
    if not observations and not unavailable_targets and not download_errors:
        raise ValueError(
            "manifest has no observations and no recorded archive-unavailability/download states."
        )
    return path, raw, manifest, cohort_id, observations


def _preprocess_source(source_path, output_path, source_record, quality_equals=0.0):
    time_column = source_record.get("time_column", "time")
    flux_column = source_record.get("flux_column", "pdcsap_flux")
    quality_column = source_record.get("quality_column", "quality")
    for name, value in (
        ("time_column", time_column),
        ("flux_column", flux_column),
        ("quality_column", quality_column),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"source_files.{name} must be a non-empty string.")

    frame = pd.read_csv(source_path)
    missing = [column for column in (time_column, flux_column, quality_column) if column not in frame]
    if missing:
        raise ValueError(
            f"{source_path.name} is missing required columns: {', '.join(missing)}."
        )

    time_values = pd.to_numeric(frame[time_column], errors="coerce").to_numpy(dtype=float)
    flux_values = pd.to_numeric(frame[flux_column], errors="coerce").to_numpy(dtype=float)
    quality_values = pd.to_numeric(frame[quality_column], errors="coerce").to_numpy(dtype=float)

    finite_time = np.isfinite(time_values)
    finite_flux = np.isfinite(flux_values)
    quality_match = np.isfinite(quality_values) & (quality_values == float(quality_equals))
    usable = finite_time & finite_flux & quality_match

    if not np.any(usable):
        raise ValueError(f"{source_path.name} has no usable cadences under quality={quality_equals}.")
    baseline = float(np.median(flux_values[usable]))
    if not np.isfinite(baseline) or baseline <= 0:
        raise ValueError(f"{source_path.name} has an invalid normalization baseline.")

    # Match the original TESS preprocessing rule: only quality-accepted
    # cadences receive normalized values; excluded rows remain NaN.
    normalized_flux = np.full(len(frame), np.nan, dtype=float)
    relative_flux = np.full(len(frame), np.nan, dtype=float)
    normalized_flux[usable] = flux_values[usable] / baseline
    relative_flux[usable] = normalized_flux[usable] - 1.0

    reasons = np.full(len(frame), "", dtype=object)
    reasons[~finite_time] += "invalid_time;"
    reasons[~finite_flux] += "invalid_flux;"
    reasons[~quality_match] += "quality_flag_not_accepted;"
    reasons[usable] = ""

    processed = frame.copy()
    processed["time"] = time_values
    processed["raw_flux"] = flux_values
    processed["quality_flag"] = quality_values
    processed["normalized_flux"] = normalized_flux
    processed["relative_flux"] = relative_flux
    processed["usable_for_initial_analysis"] = usable
    processed["exclusion_reason"] = reasons
    processed["normalization_baseline"] = baseline

    flux_error_column = source_record.get("flux_error_column")
    if flux_error_column is None:
        if "pdcsap_flux_err" in frame.columns:
            flux_error_column = "pdcsap_flux_err"
        elif "flux_err" in frame.columns:
            flux_error_column = "flux_err"
    if flux_error_column and flux_error_column not in frame.columns:
        raise ValueError(
            f"{source_path.name} is missing declared flux-error column {flux_error_column!r}."
        )
    if flux_error_column:
        flux_error = pd.to_numeric(frame[flux_error_column], errors="coerce").to_numpy(dtype=float)
        valid_error = np.isfinite(flux_error) & (flux_error > 0)
        selected_with_valid_error = int(np.sum(usable & valid_error))
    else:
        selected_with_valid_error = 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    processed.to_csv(output_path, index=False)

    selected_times = np.sort(time_values[usable])
    gaps = np.diff(selected_times)
    cadence = float(np.median(gaps)) if gaps.size else None
    largest_gap = float(np.max(gaps)) if gaps.size else None

    return {
        "source_path_as_declared": source_record["path"],
        "source_filename": source_path.name,
        "source_sha256": _sha256(source_path),
        "processed_path": str(output_path),
        "processed_filename": output_path.name,
        "processed_sha256": _sha256(output_path),
        "time_column": time_column,
        "flux_column": flux_column,
        "quality_column": quality_column,
        "flux_error_column": flux_error_column,
        "quality_equals": float(quality_equals),
        "sector_id": source_record.get("sector_id"),
        "mast_product_metadata": source_record.get("mast_product_metadata"),
        "raw_rows": int(len(frame)),
        "valid_time_rows": int(np.sum(finite_time)),
        "valid_flux_rows": int(np.sum(finite_flux)),
        "quality_accepted_rows": int(np.sum(quality_match)),
        "usable_rows": int(np.sum(usable)),
        "excluded_rows": int(len(frame) - np.sum(usable)),
        "selected_with_valid_flux_error": selected_with_valid_error,
        "normalization_baseline": baseline,
        "normalization": "selected_flux / per_product_median - 1",
        "quality_filter": f"quality_flag == {float(quality_equals)}",
        "interpolation_applied": False,
        "time_span_days": (
            float(selected_times[-1] - selected_times[0]) if selected_times.size > 1 else 0.0
        ),
        "median_cadence_days": cadence,
        "largest_gap_days": largest_gap,
    }


def preprocess_tess_cohort_manifest(manifest_path, output_dir, *, quality_equals=0.0):
    if not np.isfinite(float(quality_equals)):
        raise ValueError("quality_equals must be finite.")
    manifest_path, manifest_bytes, source_manifest, cohort_id, observations = _load_manifest(manifest_path)
    output_dir = Path(output_dir).resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. Use a new directory for each preprocessing run."
        )
    output_dir.mkdir(parents=True, exist_ok=True)

    seen_ids = set()
    processed_observations = []
    for index, observation in enumerate(observations):
        context = f"manifest.observations[{index}]"
        if not isinstance(observation, dict):
            raise ValueError(f"{context} must be a JSON object.")
        observation_id = _safe_identifier(
            _required_text(observation, "observation_id", context),
            f"{context}.observation_id",
        )
        if observation_id in seen_ids:
            raise ValueError(f"Duplicate observation_id: {observation_id}")
        seen_ids.add(observation_id)

        target_id = _required_text(observation, "target_id", context)
        mission = _required_text(observation, "mission", context).upper()
        instrument = _required_text(observation, "instrument", context)
        time_system = _required_text(observation, "time_system", context)
        if mission != "TESS" or instrument.upper() not in {"SPOC", "TESS-SPOC"} or time_system.upper() != "BTJD":
            raise ValueError(
                f"{context} must describe TESS SPOC BTJD products (or TESS-SPOC BTJD products); received "
                f"{mission}/{instrument}/{time_system}."
            )
        selection_rationale = _required_text(observation, "selection_rationale", context)
        source_files = observation.get("source_files")
        if not isinstance(source_files, list) or not source_files:
            raise ValueError(f"{context}.source_files must be a non-empty list.")

        observation_dir = output_dir / observation_id
        processed_files = []
        source_reports = []
        output_names = set()
        for source_index, source_record in enumerate(source_files):
            source_context = f"{context}.source_files[{source_index}]"
            if not isinstance(source_record, dict):
                raise ValueError(f"{source_context} must be a JSON object.")
            declared_path = _required_text(source_record, "path", source_context)
            source_path = (manifest_path.parent / declared_path).resolve()
            if not source_path.is_file():
                raise FileNotFoundError(f"Source CSV does not exist: {source_path}")
            output_name = f"{source_path.stem}_processed.csv"
            if output_name in output_names:
                raise ValueError(
                    f"{context} contains duplicate source basenames that would overwrite: {output_name}"
                )
            output_names.add(output_name)
            output_path = observation_dir / output_name
            report = _preprocess_source(
                source_path,
                output_path,
                source_record,
                quality_equals=quality_equals,
            )
            report["processed_path"] = str(output_path.relative_to(output_dir))
            source_reports.append(report)
            processed_files.append(report["processed_path"])

        processed_observations.append({
            "observation_id": observation_id,
            "target_id": target_id,
            "mission": mission,
            "instrument": instrument,
            "time_system": time_system,
            "selection_rationale": selection_rationale,
            "target_selection_metadata": observation.get("target_selection_metadata"),
            "search_query": observation.get("search_query"),
            "selection_counts": observation.get("selection_counts"),
            "sector_or_quarter_ids": observation.get(
                "sector_or_quarter_ids",
                [report["sector_id"] for report in source_reports if report["sector_id"] is not None],
            ),
            "processed_files": processed_files,
            "source_products": source_reports,
        })

    result = {
        "schema_version": "1.0",
        "preprocessor_version": PREPROCESSOR_VERSION,
        "cohort_id": cohort_id,
        "source_manifest_filename": manifest_path.name,
        "source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "fetcher_version": source_manifest.get("fetcher_version"),
        "target_manifest_filename": source_manifest.get("target_manifest_filename"),
        "target_manifest_sha256": source_manifest.get("target_manifest_sha256"),
        "retrieval_started_at_utc": source_manifest.get("retrieval_started_at_utc"),
        "retrieved_at_utc": source_manifest.get("retrieved_at_utc"),
        "fetcher_software_versions": source_manifest.get("software_versions"),
        "preprocessor_software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "source_query_defaults": source_manifest.get("query_defaults"),
        "unavailable_targets": source_manifest.get("unavailable_targets", []),
        "download_errors": source_manifest.get("download_errors", []),
        "quality_filter": {"rule": "quality_flag_equals", "value": float(quality_equals)},
        "observations": processed_observations,
        "limitations": [
            "This preprocessing step normalizes each source product independently using the median of accepted cadences.",
            "Quality flags are retained; only the configured exact quality value is used for initial-analysis eligibility.",
            "No transit detection, injection, ground-truth label, completeness estimate, or mission-performance conclusion is produced here.",
            "The caller is responsible for ensuring all products within an observation use the declared time system and compatible flux semantics.",
        ],
    }
    output_path = output_dir / "processed_cohort_manifest.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result, output_path


def main():
    parser = argparse.ArgumentParser(
        description="Preprocess multiple TESS SPOC light-curve CSV products."
    )
    parser.add_argument("--manifest", required=True, help="JSON manifest of targets and raw source CSV files.")
    parser.add_argument("--output-dir", required=True, help="Directory for processed CSVs and cohort manifest.")
    parser.add_argument(
        "--quality-equals",
        type=float,
        default=0.0,
        help="Accepted exact quality-flag value (default: 0).",
    )
    args = parser.parse_args()
    result, output_path = preprocess_tess_cohort_manifest(
        args.manifest,
        args.output_dir,
        quality_equals=args.quality_equals,
    )
    print(json.dumps({
        "cohort_id": result["cohort_id"],
        "observation_count": len(result["observations"]),
        "processed_manifest": str(output_path),
        "source_manifest_sha256": result["source_manifest_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
