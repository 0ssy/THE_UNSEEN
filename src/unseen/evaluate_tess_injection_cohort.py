"""Multi-observation, multi-epoch blind transit-injection recovery evaluation."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import astropy
import numpy as np
import pandas as pd
from astropy.timeseries import BoxLeastSquares


EVALUATOR_VERSION = "tess-injection-cohort-evaluator-0.1.0"
HARMONIC_RATIOS = {
    "half_period": 0.5,
    "double_period": 2.0,
    "one_third_period": 1.0 / 3.0,
    "triple_period": 3.0,
    "two_thirds_period": 2.0 / 3.0,
    "three_halves_period": 1.5,
}


def _sha256_bytes(payload):
    return hashlib.sha256(payload).hexdigest()


def _stable_seed(seed, key):
    digest = hashlib.sha256(f"{int(seed)}|{key}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


def _boolean_mask(series, context):
    if pd.api.types.is_bool_dtype(series):
        return series.to_numpy(dtype=bool)
    mapping = {
        "true": True, "1": True, "yes": True,
        "false": False, "0": False, "no": False,
    }
    values = []
    for value in series:
        if isinstance(value, (bool, np.bool_)):
            values.append(bool(value))
            continue
        key = str(value).strip().lower()
        if key not in mapping:
            raise ValueError(f"{context} contains an invalid boolean value: {value!r}")
        values.append(mapping[key])
    return np.asarray(values, dtype=bool)


def load_processed_observation(manifest_path, observation):
    manifest_path = Path(manifest_path).resolve()
    if not isinstance(observation, dict):
        raise ValueError("Each processed observation must be a JSON object.")
    required = (
        "observation_id", "target_id", "mission", "instrument",
        "time_system", "selection_rationale", "processed_files",
    )
    missing = [key for key in required if key not in observation]
    if missing:
        raise ValueError(f"Observation is missing required fields: {', '.join(missing)}")
    mission = str(observation["mission"]).upper()
    instrument = str(observation["instrument"]).upper()
    time_system = str(observation["time_system"]).upper()
    if mission != "TESS" or instrument != "SPOC" or time_system != "BTJD":
        raise ValueError(
            "This injection evaluator currently supports TESS SPOC BTJD observations only."
        )
    processed_files = observation["processed_files"]
    if not isinstance(processed_files, list) or not processed_files:
        raise ValueError("processed_files must be a non-empty list.")

    frames = []
    file_records = []
    for relative_path in processed_files:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValueError("Every processed_files entry must be a non-empty path string.")
        path = (manifest_path.parent / relative_path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Processed light curve does not exist: {path}")
        frame = pd.read_csv(path)
        required_columns = ("time", "relative_flux", "usable_for_initial_analysis")
        missing_columns = [column for column in required_columns if column not in frame]
        if missing_columns:
            raise ValueError(
                f"{path.name} is missing required columns: {', '.join(missing_columns)}"
            )
        time = pd.to_numeric(frame["time"], errors="coerce").to_numpy(dtype=float)
        flux = pd.to_numeric(frame["relative_flux"], errors="coerce").to_numpy(dtype=float)
        usable = _boolean_mask(
            frame["usable_for_initial_analysis"],
            f"{path.name}.usable_for_initial_analysis",
        )
        finite_time = np.isfinite(time)
        usable = usable & finite_time & np.isfinite(flux)
        frames.append(pd.DataFrame({
            "time": time[finite_time],
            "relative_flux": flux[finite_time],
            "usable": usable[finite_time],
        }))
        payload = path.read_bytes()
        file_records.append({
            "path": relative_path,
            "filename": path.name,
            "sha256": _sha256_bytes(payload),
            "rows": int(len(frame)),
            "finite_time_rows": int(np.sum(finite_time)),
            "usable_rows": int(np.sum(usable)),
        })

    combined = pd.concat(frames, ignore_index=True).sort_values("time")
    times = combined["time"].to_numpy(dtype=float)
    flux = combined["relative_flux"].to_numpy(dtype=float)
    usable = combined["usable"].to_numpy(dtype=bool)

    if times.size < 2:
        raise ValueError(f"{observation['observation_id']} has fewer than two finite time samples.")
    if np.any(np.diff(times) <= 0):
        raise ValueError(
            f"{observation['observation_id']} has duplicate or non-increasing timestamps "
            "across its processed files; resolve overlaps before combining sectors."
        )
    if np.sum(usable) < 2:
        raise ValueError(f"{observation['observation_id']} has fewer than two usable cadences.")

    cadence_diffs = np.diff(times)
    return {
        "observation_id": observation["observation_id"],
        "target_id": observation["target_id"],
        "mission": mission,
        "instrument": instrument,
        "time_system": time_system,
        "selection_rationale": observation["selection_rationale"],
        "target_selection_metadata": observation.get("target_selection_metadata"),
        "search_query": observation.get("search_query"),
        "selection_counts": observation.get("selection_counts"),
        "sector_or_quarter_ids": observation.get("sector_or_quarter_ids", []),
        "source_products": observation.get("source_products", []),
        "files": file_records,
        "time": times,
        "relative_flux": flux,
        "usable": usable,
        "summary": {
            "raw_finite_time_cadences": int(times.size),
            "usable_cadences": int(np.sum(usable)),
            "excluded_cadences": int(times.size - np.sum(usable)),
            "baseline_days": float(times[-1] - times[0]),
            "median_cadence_days": float(np.median(cadence_diffs)),
            "largest_gap_days": float(np.max(cadence_diffs)),
        },
    }


def inject_box_transit(time, relative_flux, usable, *, period_days, depth, duration_hours, epoch):
    """Inject a multiplicative, box-shaped transit into usable relative-flux samples."""
    period_days = float(period_days)
    depth = float(depth)
    duration_days = float(duration_hours) / 24.0
    if (
        not np.isfinite(period_days) or not np.isfinite(depth)
        or not np.isfinite(duration_days) or not np.isfinite(float(epoch))
        or period_days <= 0 or not 0 < depth < 1 or duration_days <= 0
    ):
        raise ValueError("Injection period, depth, duration and epoch must be finite and physical.")
    if duration_days >= period_days:
        raise ValueError("Transit duration must be shorter than the orbital period.")

    time = np.asarray(time, dtype=float)
    relative_flux = np.asarray(relative_flux, dtype=float)
    usable = np.asarray(usable, dtype=bool)
    if not (time.shape == relative_flux.shape == usable.shape):
        raise ValueError("time, relative_flux and usable arrays must have identical shapes.")

    phase = (time - float(epoch) + period_days / 2.0) % period_days - period_days / 2.0
    in_transit = np.abs(phase) <= duration_days / 2.0
    injected = relative_flux.copy()
    selected = usable & in_transit
    injected[selected] = (1.0 + relative_flux[selected]) * (1.0 - depth) - 1.0

    minimum_cycle = int(np.ceil((float(np.min(time)) - float(epoch)) / period_days))
    maximum_cycle = int(np.floor((float(np.max(time)) - float(epoch)) / period_days))
    expected_count = max(0, maximum_cycle - minimum_cycle + 1)
    transit_numbers = np.rint((time - float(epoch)) / period_days).astype(int)
    observed_numbers = np.unique(transit_numbers[selected])

    in_transit_all_count = int(np.sum(in_transit))
    in_transit_usable_count = int(np.sum(selected))
    return {
        "injected_relative_flux": injected,
        "in_transit_mask": in_transit,
        "expected_transit_count": expected_count,
        "observed_transit_count": int(observed_numbers.size),
        "in_transit_cadences_all": in_transit_all_count,
        "in_transit_cadences_usable": in_transit_usable_count,
        "observed_transit_fraction": (
            float(observed_numbers.size / expected_count) if expected_count else None
        ),
        "in_transit_quality_retention_fraction": (
            float(in_transit_usable_count / in_transit_all_count)
            if in_transit_all_count else None
        ),
    }


def run_blind_bls(
    time,
    relative_flux,
    *,
    min_period_days,
    max_period_days,
    duration_grid_hours,
    period_grid_size=1500,
):
    """Run BLS over a fixed period range without receiving injection truth."""
    time = np.asarray(time, dtype=float)
    relative_flux = np.asarray(relative_flux, dtype=float)
    valid = np.isfinite(time) & np.isfinite(relative_flux)
    time = time[valid]
    relative_flux = relative_flux[valid]
    if time.size < 100:
        raise ValueError("Blind BLS requires at least 100 finite usable cadences.")
    if not 0 < float(min_period_days) < float(max_period_days):
        raise ValueError("min_period_days must be positive and less than max_period_days.")
    if int(period_grid_size) < 100:
        raise ValueError("period_grid_size must be at least 100.")
    durations = np.asarray(duration_grid_hours, dtype=float) / 24.0
    if durations.size == 0 or np.any(~np.isfinite(durations)) or np.any(durations <= 0):
        raise ValueError("duration_grid_hours must contain positive finite durations.")
    if np.any(durations >= float(min_period_days)):
        raise ValueError("Every blind-search duration must be shorter than min_period_days.")

    model = BoxLeastSquares(time, relative_flux)
    periods = np.linspace(
        float(min_period_days),
        float(max_period_days),
        int(period_grid_size),
    )
    coarse = model.power(periods, durations, objective="likelihood")
    if not np.any(np.isfinite(coarse.power)):
        raise ValueError("BLS returned no finite power values on the blind period grid.")
    coarse_best = int(np.nanargmax(coarse.power))
    coarse_period = float(coarse.period[coarse_best])
    step = (float(max_period_days) - float(min_period_days)) / (int(period_grid_size) - 1)
    fine_low = max(float(min_period_days), coarse_period - step)
    fine_high = min(float(max_period_days), coarse_period + step)
    fine_periods = np.linspace(fine_low, fine_high, 101)
    refined = model.power(fine_periods, durations, objective="likelihood")
    if not np.any(np.isfinite(refined.power)):
        raise ValueError("BLS returned no finite power values on the refinement grid.")
    best = int(np.nanargmax(refined.power))
    return {
        "period_days": float(refined.period[best]),
        "duration_hours": float(refined.duration[best] * 24.0),
        "depth": float(refined.depth[best]),
        "transit_time": float(refined.transit_time[best]),
        "power": float(refined.power[best]),
        "coarse_grid_points": int(periods.size),
        "refinement_grid_points": int(fine_periods.size),
        "search_min_period_days": float(min_period_days),
        "search_max_period_days": float(max_period_days),
    }


def classify_period_recovery(injected_period, recovered_period, tolerance=0.01):
    relative_error = (float(recovered_period) - float(injected_period)) / float(injected_period)
    if abs(relative_error) <= float(tolerance):
        return "exact_period_recovery", relative_error, None
    ratio = float(recovered_period) / float(injected_period)
    for name, expected_ratio in HARMONIC_RATIOS.items():
        if abs(ratio - expected_ratio) / expected_ratio <= float(tolerance):
            return "harmonic_alias", relative_error, name
    return "not_recovered", relative_error, None


def _summarize_trials(rows):
    total = len(rows)
    eligible = [
        row for row in rows
        if row["recovery_status"] in {
            "exact_period_recovery", "harmonic_alias", "not_recovered"
        }
    ]
    exact = sum(row["recovery_status"] == "exact_period_recovery" for row in eligible)
    harmonic = sum(row["recovery_status"] == "harmonic_alias" for row in eligible)
    not_recovered = sum(row["recovery_status"] == "not_recovered" for row in eligible)
    baseline_known = [
        row for row in eligible if row["baseline_period_status"] is not None
    ]
    baseline_exact = sum(
        row["baseline_period_already_matched"] is True for row in baseline_known
    )
    incremental_known = [
        row for row in eligible
        if row["incremental_exact_period_recovery"] is not None
    ]
    incremental_exact = sum(
        row["incremental_exact_period_recovery"] is True for row in incremental_known
    )
    coverage_fractions = [
        float(row["observed_transit_fraction"])
        for row in rows
        if row.get("observed_transit_fraction") is not None
        and np.isfinite(float(row["observed_transit_fraction"]))
    ]
    observed_counts = [
        float(row["observed_transit_count"])
        for row in rows
        if row.get("observed_transit_count") is not None
    ]
    expected_counts = [
        float(row["expected_transit_count"])
        for row in rows
        if row.get("expected_transit_count") is not None
    ]
    harmonic_alias_type_counts = {}
    for row in eligible:
        if row["recovery_status"] != "harmonic_alias":
            continue
        alias_type = row.get("harmonic_alias_type") or "unspecified"
        harmonic_alias_type_counts[alias_type] = (
            harmonic_alias_type_counts.get(alias_type, 0) + 1
        )
    return {
        "trial_count": total,
        "eligible_trial_count": len(eligible),
        "exact_period_match_count": exact,
        "harmonic_alias_count": harmonic,
        "not_recovered_count": not_recovered,
        "baseline_exact_period_match_count": baseline_exact,
        "incremental_exact_period_recovery_count": incremental_exact,
        "insufficient_observed_transits_count": sum(
            row["recovery_status"] == "insufficient_observed_transits" for row in rows
        ),
        "insufficient_usable_cadences_count": sum(
            row["recovery_status"] == "insufficient_usable_cadences" for row in rows
        ),
        "exact_period_match_rate": (
            float(exact / len(eligible)) if eligible else None
        ),
        "incremental_exact_period_recovery_rate": (
            float(incremental_exact / len(incremental_known))
            if incremental_known else None
        ),
        "baseline_exact_period_match_rate": (
            float(baseline_exact / len(baseline_known)) if baseline_known else None
        ),
        "harmonic_alias_rate": (
            float(harmonic / len(eligible)) if eligible else None
        ),
        "not_recovered_rate": (
            float(not_recovered / len(eligible)) if eligible else None
        ),
        "observed_transit_fraction_mean": (
            float(np.mean(coverage_fractions)) if coverage_fractions else None
        ),
        "observed_transit_fraction_median": (
            float(np.median(coverage_fractions)) if coverage_fractions else None
        ),
        "observed_transit_fraction_min": (
            float(np.min(coverage_fractions)) if coverage_fractions else None
        ),
        "observed_transit_fraction_max": (
            float(np.max(coverage_fractions)) if coverage_fractions else None
        ),
        "mean_observed_transit_count": (
            float(np.mean(observed_counts)) if observed_counts else None
        ),
        "mean_expected_transit_count": (
            float(np.mean(expected_counts)) if expected_counts else None
        ),
        "harmonic_alias_type_counts": dict(sorted(harmonic_alias_type_counts.items())),
    }


def _group_summaries(rows, key):
    groups = {}
    for row in rows:
        value = str(row[key])
        groups.setdefault(value, []).append(row)
    return {value: _summarize_trials(group) for value, group in sorted(groups.items())}


def _injection_configuration_summaries(rows):
    groups = {}
    for row in rows:
        key = "P{}d_D{}_T{}h".format(
            row["period_days_injected"],
            row["depth_fraction_injected"],
            row["duration_hours_injected"],
        )
        groups.setdefault(key, []).append(row)
    return {key: _summarize_trials(group) for key, group in sorted(groups.items())}


def evaluate_tess_injection_cohort(
    manifest_path,
    *,
    periods_days=(2.0, 4.0, 7.0),
    depths=(0.001, 0.003, 0.005),
    injection_durations_hours=(2.0,),
    epochs_per_configuration=5,
    min_period_days=1.0,
    max_period_days=10.0,
    duration_grid_hours=(1.0, 2.0, 3.0, 4.0),
    period_grid_size=1500,
    period_tolerance=0.01,
    min_usable_cadences=100,
    seed=42,
):
    manifest_path = Path(manifest_path).resolve()
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != "1.0":
        raise ValueError("Processed cohort manifest schema_version must be '1.0'.")
    observations = manifest.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ValueError("Processed cohort manifest must contain observations.")
    cohort_id = manifest.get("cohort_id")
    if not isinstance(cohort_id, str) or not cohort_id.strip():
        raise ValueError("Processed cohort manifest requires a non-empty cohort_id.")

    periods_days = [float(value) for value in periods_days]
    depths = [float(value) for value in depths]
    injection_durations_hours = [float(value) for value in injection_durations_hours]
    duration_grid_hours = [float(value) for value in duration_grid_hours]
    if not np.isfinite(float(min_period_days)) or not np.isfinite(float(max_period_days)):
        raise ValueError("Blind search period bounds must be finite.")
    if not periods_days or any(not np.isfinite(value) or value <= 0 for value in periods_days):
        raise ValueError("periods_days must contain positive values.")
    if any(not 0 < value < 1 for value in depths):
        raise ValueError("depths must be fractions strictly between zero and one.")
    if any(not np.isfinite(value) or value <= 0 for value in injection_durations_hours):
        raise ValueError("injection_durations_hours must be positive and finite.")
    if any(value < min_period_days or value > max_period_days for value in periods_days):
        raise ValueError("Every injected period must lie within the blind search range.")
    if int(epochs_per_configuration) < 1 or int(epochs_per_configuration) != epochs_per_configuration:
        raise ValueError("epochs_per_configuration must be a positive integer.")
    if int(min_usable_cadences) < 100 or int(min_usable_cadences) != min_usable_cadences:
        raise ValueError("min_usable_cadences must be an integer of at least 100.")
    if not 0 < float(period_tolerance) < 0.1:
        raise ValueError("period_tolerance must be between zero and 0.1.")

    loaded = []
    observation_ids = set()
    observation_groups = set()
    processed_file_hashes = set()
    for observation in observations:
        if not isinstance(observation, dict):
            raise ValueError("Every observation entry must be a JSON object.")
        for field in (
            "observation_id", "target_id", "mission", "instrument",
            "time_system", "selection_rationale",
        ):
            value = observation.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Every observation requires a non-empty {field}.")
        observation_id = observation.get("observation_id")
        if not isinstance(observation_id, str) or not observation_id:
            raise ValueError("Every observation requires a non-empty observation_id.")
        if observation_id in observation_ids:
            raise ValueError(f"Duplicate observation_id: {observation_id}")
        observation_ids.add(observation_id)
        loaded_observation = load_processed_observation(manifest_path, observation)
        group_key = (
            loaded_observation["target_id"],
            loaded_observation["mission"],
            loaded_observation["instrument"],
            loaded_observation["time_system"],
        )
        if group_key in observation_groups:
            raise ValueError(
                "Group all products for the same target/mission/instrument/time system "
                "into one observation_id to avoid duplicate weighting."
            )
        observation_groups.add(group_key)
        for source_file in loaded_observation["files"]:
            file_hash = source_file["sha256"]
            if file_hash in processed_file_hashes:
                raise ValueError(
                    "The same processed light-curve file is referenced by multiple observations."
                )
            processed_file_hashes.add(file_hash)
        loaded.append(loaded_observation)

    trial_results = []
    observation_summaries = []
    for observation in loaded:
        time = observation["time"]
        flux = observation["relative_flux"]
        usable = observation["usable"]
        usable_time = time[usable]
        usable_flux = flux[usable]
        if usable_time.size < int(min_usable_cadences):
            control_bls = None
            control_error = "insufficient_usable_cadences"
        else:
            control_bls = run_blind_bls(
                usable_time,
                usable_flux,
                min_period_days=min_period_days,
                max_period_days=max_period_days,
                duration_grid_hours=duration_grid_hours,
                period_grid_size=period_grid_size,
            )
            control_error = None

        observation_rows = []
        for period in periods_days:
            for depth in depths:
                for injection_duration in injection_durations_hours:
                    key = "{}|{}|{}|{}".format(
                        observation["observation_id"], period, depth, injection_duration
                    )
                    epoch_rng = np.random.default_rng(_stable_seed(seed, key))
                    epochs = time[0] + epoch_rng.uniform(
                        0.0, period, size=int(epochs_per_configuration)
                    )
                    for epoch_index, epoch in enumerate(epochs):
                        injected = inject_box_transit(
                            time,
                            flux,
                            usable,
                            period_days=period,
                            depth=depth,
                            duration_hours=injection_duration,
                            epoch=float(epoch),
                        )
                        row = {
                            "observation_id": observation["observation_id"],
                            "target_id": observation["target_id"],
                            "mission": observation["mission"],
                            "instrument": observation["instrument"],
                            "time_system": observation["time_system"],
                            "period_days_injected": period,
                            "depth_fraction_injected": depth,
                            "duration_hours_injected": injection_duration,
                            "epoch_injected": float(epoch),
                            "epoch_index": int(epoch_index),
                            "expected_transit_count": injected["expected_transit_count"],
                            "observed_transit_count": injected["observed_transit_count"],
                            "observed_transit_fraction": injected["observed_transit_fraction"],
                            "in_transit_cadences_all": injected["in_transit_cadences_all"],
                            "in_transit_cadences_usable": injected["in_transit_cadences_usable"],
                            "in_transit_quality_retention_fraction": injected[
                                "in_transit_quality_retention_fraction"
                            ],
                            "original_best_period_days": (
                                control_bls["period_days"] if control_bls else None
                            ),
                            "original_best_bls_power": (
                                control_bls["power"] if control_bls else None
                            ),
                            "baseline_period_status": None,
                            "baseline_period_already_matched": None,
                            "baseline_harmonic_alias_type": None,
                            "incremental_exact_period_recovery": None,
                            "recovered_period_days": None,
                            "recovered_transit_time": None,
                            "epoch_phase_error_days": None,
                            "depth_error_fraction": None,
                            "duration_error_fraction": None,
                            "recovered_duration_hours": None,
                            "recovered_depth_fraction": None,
                            "injected_best_bls_power": None,
                            "bls_power_change_from_original": None,
                            "period_error_fraction": None,
                            "harmonic_alias_type": None,
                            "recovery_status": None,
                            "control_bls_status": control_error or "evaluated",
                            "selection_rationale": observation["selection_rationale"],
                        }

                        if control_bls is not None:
                            baseline_status, _, baseline_harmonic = classify_period_recovery(
                                period,
                                control_bls["period_days"],
                                tolerance=period_tolerance,
                            )
                            row.update({
                                "baseline_period_status": baseline_status,
                                "baseline_period_already_matched": (
                                    baseline_status == "exact_period_recovery"
                                ),
                                "baseline_harmonic_alias_type": baseline_harmonic,
                            })

                        if usable_time.size < int(min_usable_cadences):
                            row["recovery_status"] = "insufficient_usable_cadences"
                        elif injected["observed_transit_count"] < 2:
                            row["recovery_status"] = "insufficient_observed_transits"
                        else:
                            recovered = run_blind_bls(
                                usable_time,
                                injected["injected_relative_flux"][usable],
                                min_period_days=min_period_days,
                                max_period_days=max_period_days,
                                duration_grid_hours=duration_grid_hours,
                                period_grid_size=period_grid_size,
                            )
                            status, period_error, harmonic = classify_period_recovery(
                                period,
                                recovered["period_days"],
                                tolerance=period_tolerance,
                            )
                            phase_error = (
                                (recovered["transit_time"] - float(epoch) + period / 2.0)
                                % period
                            ) - period / 2.0
                            power_change = (
                                recovered["power"] - control_bls["power"]
                                if control_bls is not None else None
                            )
                            power_increased = (
                                bool(power_change > 0.0) if power_change is not None else None
                            )
                            incremental_recovery = (
                                None
                                if row["baseline_period_already_matched"] is None
                                or power_increased is None
                                else (
                                    status == "exact_period_recovery"
                                    and row["baseline_period_already_matched"] is False
                                    and power_increased is True
                                )
                            )
                            row.update({
                                "recovered_period_days": recovered["period_days"],
                                "recovered_transit_time": recovered["transit_time"],
                                "epoch_phase_error_days": float(phase_error),
                                "recovered_duration_hours": recovered["duration_hours"],
                                "duration_error_fraction": (
                                    (recovered["duration_hours"] - injection_duration)
                                    / injection_duration
                                ),
                                "recovered_depth_fraction": recovered["depth"],
                                "depth_error_fraction": (
                                    (recovered["depth"] - depth) / depth
                                ),
                                "injected_best_bls_power": recovered["power"],
                                "bls_power_change_from_original": power_change,
                                "bls_power_increased_from_baseline": power_increased,
                                "period_error_fraction": period_error,
                                "harmonic_alias_type": harmonic,
                                "recovery_status": status,
                                "incremental_exact_period_recovery": incremental_recovery,
                                "blind_search_grid_points": recovered["coarse_grid_points"],
                            })
                        trial_results.append(row)
                        observation_rows.append(row)

        observation_summaries.append({
            "observation_id": observation["observation_id"],
            "target_id": observation["target_id"],
            "mission": observation["mission"],
            "instrument": observation["instrument"],
            "time_system": observation["time_system"],
            "selection_rationale": observation["selection_rationale"],
            "target_selection_metadata": observation["target_selection_metadata"],
            "search_query": observation["search_query"],
            "selection_counts": observation["selection_counts"],
            "sector_or_quarter_ids": observation["sector_or_quarter_ids"],
            "source_files": observation["files"],
            "light_curve_summary": observation["summary"],
            "original_light_curve_blind_bls": control_bls,
            "original_light_curve_bls_status": control_error or "evaluated",
            "recovery_summary": _summarize_trials(observation_rows),
        })

    return {
        "experiment": "THE_UNSEEN multi-observation blind box-transit injection recovery",
        "evaluator_version": EVALUATOR_VERSION,
        "cohort_id": manifest.get("cohort_id"),
        "processed_manifest_filename": manifest_path.name,
        "processed_manifest_sha256": _sha256_bytes(manifest_bytes),
        "source_manifest_sha256": manifest.get("source_manifest_sha256"),
        "fetcher_version": manifest.get("fetcher_version"),
        "target_manifest_filename": manifest.get("target_manifest_filename"),
        "target_manifest_sha256": manifest.get("target_manifest_sha256"),
        "retrieval_started_at_utc": manifest.get("retrieval_started_at_utc"),
        "retrieved_at_utc": manifest.get("retrieved_at_utc"),
        "fetcher_software_versions": manifest.get("fetcher_software_versions"),
        "preprocessor_software_versions": manifest.get("preprocessor_software_versions"),
        "evaluator_software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "astropy": astropy.__version__,
        },
        "source_query_defaults": manifest.get("source_query_defaults"),
        "quality_filter": manifest.get("quality_filter"),
        "unavailable_targets": manifest.get("unavailable_targets", []),
        "download_errors": manifest.get("download_errors", []),
        "parameters": {
            "periods_days": periods_days,
            "depths": depths,
            "injection_durations_hours": injection_durations_hours,
            "epochs_per_configuration": int(epochs_per_configuration),
            "epoch_distribution": "uniform phase over [first_time, first_time + injected_period)",
            "blind_search_period_range_days": [float(min_period_days), float(max_period_days)],
            "blind_search_duration_grid_hours": duration_grid_hours,
            "blind_search_period_grid_size": int(period_grid_size),
            "period_tolerance_fraction": float(period_tolerance),
            "minimum_usable_cadences": int(min_usable_cadences),
            "random_seed": int(seed),
            "injection_model": "multiplicative box-shaped transit; no limb darkening or ingress/egress",
        },
        "summary": {
            "target_count": len({item["target_id"] for item in loaded}),
            "processed_target_count": len({item["target_id"] for item in loaded}),
            "requested_target_count": len({
                item["target_id"] for item in loaded
            } | {
                item.get("target_id") for item in manifest.get("unavailable_targets", [])
                if item.get("target_id")
            } | {
                item.get("target_id") for item in manifest.get("download_errors", [])
                if item.get("target_id")
            }),
            "unavailable_target_count": len(manifest.get("unavailable_targets", [])),
            "download_error_target_count": len(manifest.get("download_errors", [])),
            "observation_count": len(loaded),
            **_summarize_trials(trial_results),
        },
        "summary_by_target": _group_summaries(trial_results, "target_id"),
        "summary_by_mission": _group_summaries(trial_results, "mission"),
        "summary_by_observation": _group_summaries(trial_results, "observation_id"),
        "summary_by_injection_configuration": _injection_configuration_summaries(trial_results),
        "observation_summaries": observation_summaries,
        "trial_results": trial_results,
        "interpretation_limits": [
            "The blind BLS search receives only time and injected light-curve flux; injected period, depth and epoch are used only after the search for scoring.",
            "The original-light-curve BLS result is a baseline, not a guaranteed negative control; real astrophysical signals may already be present.",
            "BLS power is not a calibrated false-alarm probability.",
            "Exact period recovery is defined by the configured relative-period tolerance; harmonic aliases are reported separately.",
            "Trials with fewer than two observed injected transits are excluded from the period-recovery denominator and reported separately.",
            "The injection is a box-shaped multiplicative dimming without limb darkening, ingress/egress, or an instrument-specific transit response.",
            "Recovery rates are conditional on the supplied target cohort, quality filter, search range, cadence, and noise properties. They are not universal mission completeness estimates.",
            "A multi-target claim requires multiple independently selected targets and a documented selection rationale; a one-target manifest is only a pipeline smoke test.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate multi-target, multi-epoch blind transit injection recovery."
    )
    parser.add_argument("--manifest", required=True, help="Processed cohort manifest JSON.")
    parser.add_argument("--output", required=True, help="Output JSON result path.")
    parser.add_argument("--periods-days", nargs="+", type=float, default=[2.0, 4.0, 7.0])
    parser.add_argument("--depths", nargs="+", type=float, default=[0.001, 0.003, 0.005])
    parser.add_argument("--injection-durations-hours", nargs="+", type=float, default=[2.0])
    parser.add_argument("--epochs-per-configuration", type=int, default=5)
    parser.add_argument("--min-period-days", type=float, default=1.0)
    parser.add_argument("--max-period-days", type=float, default=10.0)
    parser.add_argument("--search-durations-hours", nargs="+", type=float, default=[1.0, 2.0, 3.0, 4.0])
    parser.add_argument("--period-grid-size", type=int, default=1500)
    parser.add_argument("--period-tolerance", type=float, default=0.01)
    parser.add_argument("--min-usable-cadences", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    result = evaluate_tess_injection_cohort(
        args.manifest,
        periods_days=args.periods_days,
        depths=args.depths,
        injection_durations_hours=args.injection_durations_hours,
        epochs_per_configuration=args.epochs_per_configuration,
        min_period_days=args.min_period_days,
        max_period_days=args.max_period_days,
        duration_grid_hours=args.search_durations_hours,
        period_grid_size=args.period_grid_size,
        period_tolerance=args.period_tolerance,
        min_usable_cadences=args.min_usable_cadences,
        seed=args.seed,
    )
    output_path = Path(args.output)
    if output_path.exists():
        raise FileExistsError(
            f"Result file already exists: {output_path}. Use a new path for each evaluation run."
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(output_path),
        "cohort_id": result["cohort_id"],
        "target_count": result["summary"]["target_count"],
        "observation_count": result["summary"]["observation_count"],
        "trial_count": result["summary"]["trial_count"],
        "eligible_trial_count": result["summary"]["eligible_trial_count"],
        "exact_period_match_rate": result["summary"]["exact_period_match_rate"],
        "incremental_exact_period_recovery_rate": result["summary"][
            "incremental_exact_period_recovery_rate"
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
