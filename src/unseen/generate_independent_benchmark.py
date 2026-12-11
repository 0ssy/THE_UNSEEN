"""Generate THE UNSEEN independent scenario-family benchmark (IB1).

This generator uses a distinct event/noise model from generate_dataset.py.
The public evidence records never contain physical truth, scenario-family
names, or expected outcome labels. Truth and evaluation labels are written to
an independent file. This is a controlled simulator, not an instrument model.
"""

import argparse
import hashlib
import json
import platform
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


DATASET_VERSION = "IB1.0"
OUTCOMES = (
    "signal_detected",
    "absence_supported_within_scope",
    "missed_due_to_observation",
    "inconclusive",
    "not_observed",
)

FAMILY_SPLITS = {
    "train": (
        "dense_transit_windows",
        "scattered_visit_sequence",
        "low_snr_long_period",
    ),
    "validation": (
        "seasonal_observing_blocks",
        "irregular_cadence_noise",
    ),
    "test": (
        "instrument_state_shift",
        "multi_window_alias",
    ),
}

FAMILY_QUALITY_WEIGHTS = {
    "dense_transit_windows": {"adequate": .55, "coverage": .12, "sensitivity": .16, "noise": .12, "events": .05},
    "scattered_visit_sequence": {"adequate": .42, "coverage": .28, "sensitivity": .12, "noise": .10, "events": .08},
    "low_snr_long_period": {"adequate": .48, "coverage": .10, "sensitivity": .23, "noise": .10, "events": .09},
    "seasonal_observing_blocks": {"adequate": .48, "coverage": .34, "sensitivity": .05, "noise": .08, "events": .05},
    "irregular_cadence_noise": {"adequate": .43, "coverage": .10, "sensitivity": .12, "noise": .28, "events": .07},
    "instrument_state_shift": {"adequate": .42, "coverage": .12, "sensitivity": .28, "noise": .12, "events": .06},
    "multi_window_alias": {"adequate": .42, "coverage": .10, "sensitivity": .08, "noise": .08, "events": .32},
}


def _uniform(rng, low, high):
    return float(rng.uniform(low, high))


def _quality_conditions(rng, family, mode):
    """Create observation measurements from one of several quality regimes."""
    observed = _uniform(rng, .66, .99)
    sensitivity = _uniform(rng, .58, .99)
    noise = _uniform(rng, .04, .27)
    event_coverage = _uniform(rng, .58, .99)
    largest_gap = _uniform(rng, .03, 1.5)
    cadence = _uniform(rng, .005, .20)

    if mode == "coverage":
        observed = _uniform(rng, .12, .56)
        largest_gap = _uniform(rng, 2.0, 28.0)
    elif mode == "sensitivity":
        sensitivity = _uniform(rng, .12, .46)
    elif mode == "noise":
        noise = _uniform(rng, .34, .82)
    elif mode == "events":
        event_coverage = _uniform(rng, .08, .46)
        largest_gap = max(largest_gap, _uniform(rng, 1.0, 18.0))

    # The held-out instrument-state family changes the sensitivity/noise
    # relationship while keeping the public measurement schema unchanged.
    if family == "instrument_state_shift" and mode == "adequate":
        sensitivity = _uniform(rng, .50, .82)
        noise = _uniform(rng, .18, .34)
    if family == "multi_window_alias" and mode == "adequate":
        event_coverage = _uniform(rng, .50, .78)
        largest_gap = _uniform(rng, 1.0, 10.0)

    return {
        "observed_fraction": observed,
        "relative_sensitivity": sensitivity,
        "noise_level": noise,
        "event_coverage": event_coverage,
        "largest_gap_days": largest_gap,
        "cadence_days": cadence,
    }


def _quality_is_adequate(measurements, usable_count):
    """Independent benchmark truth rule; intentionally differs from V3."""
    return (
        usable_count > 0
        and measurements["observed_fraction"] >= .60
        and measurements["relative_sensitivity"] >= .50
        and measurements["noise_level"] <= .30
        and measurements["event_coverage"] >= .50
    )


def _generate_one(rng, family, index, seed):
    weights = FAMILY_QUALITY_WEIGHTS[family]
    modes = list(weights)
    probabilities = np.array([weights[mode] for mode in modes], dtype=float)
    probabilities = probabilities / probabilities.sum()
    mode = str(rng.choice(modes, p=probabilities))
    observation = _quality_conditions(rng, family, mode)

    total_count = int(rng.integers(1200, 9001))
    if rng.random() < .055:
        # Explicit no-usable-observation cases retain a planned observation
        # count but distinguish it from quality-limited usable samples.
        observation["observed_fraction"] = 0.0
        observation["event_coverage"] = 0.0
        observation["largest_gap_days"] = _uniform(rng, 15.0, 80.0)
        usable_count = 0
    else:
        quality_retention = _uniform(rng, .62, 1.0)
        usable_count = int(round(total_count * observation["observed_fraction"] * quality_retention))
        usable_count = max(1, min(usable_count, total_count))
    observation["usable_observations"] = usable_count
    observation["total_observations"] = total_count
    observation["measurement_notes"] = [
        "Usable-sample fraction may differ from planned-window coverage because flagged cadences are excluded."
    ]

    physical_present = bool(rng.random() < .5)
    period_days = _uniform(rng, 0.4, 22.0)
    if family == "low_snr_long_period":
        period_days = _uniform(rng, 9.0, 22.0)
    duration_hours = _uniform(rng, 0.7, 6.5)
    if family == "multi_window_alias":
        duration_hours = _uniform(rng, 1.0, 8.0)

    depth_fraction = _uniform(rng, .0004, .018) if physical_present else 0.0
    event_count = int(rng.integers(1, 15))
    if period_days > 10:
        event_count = min(event_count, int(rng.integers(1, 5)))
    if family == "low_snr_long_period":
        event_count = min(event_count, int(rng.integers(1, 4)))

    # Measurement statistic comes from a separate simplified event/noise
    # process; neither the UERE threshold constants nor labels are inputs.
    # The scalar noise_level is a normalized evidence measure; sigma_fraction
    # is an internal simulator variable and is never exposed to UERE.
    sigma_fraction = .00025 + .0045 * observation["noise_level"]
    signal_component = 0.0
    if physical_present and usable_count:
        effective_events = max(
            .05,
            event_count
            * observation["observed_fraction"]
            * observation["event_coverage"],
        )
        signal_component = (
            depth_fraction
            / sigma_fraction
            * observation["relative_sensitivity"]
            * np.sqrt(effective_events)
        )
    measured_statistic = float(signal_component + rng.normal(0.0, 1.35))

    false_alarm_rate = .012 + (.018 if observation["noise_level"] > .40 else 0.0)
    false_alarm = bool(usable_count and rng.random() < false_alarm_rate)
    candidate = bool(usable_count and (measured_statistic >= 5.0 or false_alarm))

    # The independent reference is a second noisy observing configuration,
    # not a copy of hidden physical truth. Its binary outcome is public
    # measurement evidence; the simulated truth and reference statistic stay
    # in the label file.
    reference_sensitivity = _uniform(rng, .68, .99)
    reference_noise = _uniform(rng, .05, .28)
    reference_sigma = .00025 + .0045 * reference_noise
    reference_events = int(rng.integers(5, 20))
    reference_component = 0.0
    if physical_present:
        reference_component = (
            depth_fraction / reference_sigma * reference_sensitivity
            * np.sqrt(reference_events * .82)
        )
    reference_statistic = float(reference_component + rng.normal(0.0, 1.2))
    reference_false_alarm = bool(rng.random() < .006)
    reference_candidate = bool(reference_statistic >= 5.0 or reference_false_alarm)
    reference_validation_statistic = float(reference_component + rng.normal(0.0, 1.1))
    reference_validated = bool(reference_candidate and reference_validation_statistic >= 7.0)

    adequate = _quality_is_adequate(observation, usable_count)
    if usable_count == 0:
        label = "not_observed"
        label_basis = "no_usable_observations"
    elif candidate:
        label = "signal_detected"
        label_basis = "upstream_detector_reported_candidate"
    elif reference_candidate and reference_validated and not adequate and physical_present:
        label = "missed_due_to_observation"
        label_basis = "independent_reference_detected_physical_signal_and_primary_quality_rule_failed"
    elif not physical_present and adequate:
        if reference_candidate:
            label = "inconclusive"
            label_basis = "reference_and_primary_non_detection_conflict"
        else:
            label = "absence_supported_within_scope"
            label_basis = "physical_signal_absent_and_independent_quality_rule_passed"
    else:
        label = "inconclusive"
        label_basis = "non_detection_did_not_support_absence_or_reference_confirmed_miss"

    investigation_id = f"IB1-{index:06d}"
    search_scope = "Periodic dimming search, period 0.4–22 days, depth range defined by the experiment"
    public_record = {
        "investigation_id": investigation_id,
        "target_id": f"SIM-TARGET-{index:06d}",
        "mission": "SYNTHETIC",
        "instrument": "INDEPENDENT-SIMULATOR",
        "observation": {
            key: round(value, 7) if isinstance(value, float) else value
            for key, value in observation.items()
        },
        "signal": {
            "candidate_present": candidate if usable_count else None,
            "independent_reference_candidate_present": reference_candidate,
            "independent_reference_validated": reference_validated,
            "independent_reference_method": "independent high-coverage matched-event search",
            "independent_reference_statistic": round(reference_statistic, 6),
            "period_days": round(period_days, 7) if candidate else None,
            "depth_fraction": round(depth_fraction, 8) if candidate else None,
            "duration_hours": round(duration_hours, 6) if candidate else None,
            "detection_method": "IB1 matched-event statistic",
            "detection_statistic": round(measured_statistic, 6) if usable_count else None,
            "detection_statistic_name": "matched_event_snr_proxy",
            "independent_validation": False,
            "notes": [],
        },
        "search_scope": search_scope,
        "provenance": {
            "dataset_version": DATASET_VERSION,
            "measurement_model": "IB1 event-window simulator; not a mission product",
            "processing_history": ["simulate_observation", "apply_quality_mask", "run_matched_event_detector"],
            "metric_semantics": {
                "observed_fraction": "fraction_of_planned_time_window_observed_v1",
                "relative_sensitivity": "simulator_relative_sensitivity_0_to_1_v1",
                "noise_level": "normalized_noise_index_0_to_1_v1",
                "event_coverage": "fraction_of_predicted_event_windows_sampled_v1",
                "largest_gap_days": "maximum_gap_between_usable_samples_days_v1",
                "cadence_days": "median_spacing_between_usable_samples_days_v1",
            },
            "scope_definition_id": "IB1-periodic-search-0.4-22d-v1",
        },
    }
    hidden_record = {
        "investigation_id": investigation_id,
        "split": None,
        "scenario_family": family,
        "physical_signal_present": physical_present,
        "physical_signal_depth_fraction": round(depth_fraction, 8),
        "physical_period_days": round(period_days, 7),
        "observation_quality_adequate_under_ib1_rule": adequate,
        "detector_candidate_reported": candidate if usable_count else None,
        "measured_statistic_proxy": round(measured_statistic, 6) if usable_count else None,
        "independent_reference_candidate_reported": reference_candidate,
        "independent_reference_validated": reference_validated,
        "independent_reference_validation_statistic": round(reference_validation_statistic, 6),
        "independent_reference_statistic": round(reference_statistic, 6),
        "label": label,
        "label_basis": label_basis,
        "quality_mode_for_audit": mode,
        "generation_seed": seed,
    }
    return public_record, hidden_record


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def generate(output_dir, *, per_family=250, seed=20261205):
    if per_family < 1:
        raise ValueError("per_family must be positive.")
    rng = np.random.default_rng(seed)
    public_records = []
    hidden_records = []
    split_by_family = {}
    index = 0
    for split, families in FAMILY_SPLITS.items():
        for family in families:
            split_by_family[family] = split
            for _ in range(per_family):
                index += 1
                public, hidden = _generate_one(rng, family, index, seed)
                hidden["split"] = split
                public_records.append(public)
                hidden_records.append(hidden)

    # Interleave scenario families so row order and IDs do not encode split.
    order = rng.permutation(len(public_records))
    public_records = [public_records[int(i)] for i in order]
    hidden_records = [hidden_records[int(i)] for i in order]

    observations_doc = {
        "dataset": "THE UNSEEN Independent Benchmark",
        "dataset_version": DATASET_VERSION,
        "observations": public_records,
    }
    labels_doc = {
        "dataset_version": DATASET_VERSION,
        "labels": {item["investigation_id"]: item["label"] for item in hidden_records},
        "truth": {item["investigation_id"]: item for item in hidden_records},
    }

    counts = defaultdict(Counter)
    for item in hidden_records:
        counts[item["split"]][item["label"]] += 1

    output_dir = Path(output_dir)
    observations_path = output_dir / "observations.json"
    labels_path = output_dir / "labels.json"
    partitions_path = output_dir / "partitions.json"
    _write_json(observations_path, observations_doc)
    _write_json(labels_path, labels_doc)
    partitions_doc = {
        "dataset_version": DATASET_VERSION,
        "partitions": {
            split: [item["investigation_id"] for item in hidden_records if item["split"] == split]
            for split in FAMILY_SPLITS
        },
    }
    _write_json(partitions_path, partitions_doc)

    manifest = {
        "dataset": "THE UNSEEN Independent Benchmark",
        "dataset_version": DATASET_VERSION,
        "generator": "unseen.generate_independent_benchmark",
        "generator_version": "1.0.0",
        "random_seed": seed,
        "environment": {
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
        },
        "per_family": per_family,
        "record_count": len(public_records),
        "public_evidence_file": observations_path.name,
        "hidden_labels_file": labels_path.name,
        "partition_index_file": partitions_path.name,
        "files_sha256": {
            observations_path.name: _sha256(observations_path),
            labels_path.name: _sha256(labels_path),
            partitions_path.name: _sha256(partitions_path),
        },
        "scenario_families_by_partition": {
            split: list(families) for split, families in FAMILY_SPLITS.items()
        },
        "family_partition_is_disjoint": len(set().union(*map(set, FAMILY_SPLITS.values()))) == sum(len(v) for v in FAMILY_SPLITS.values()),
        "label_counts_by_partition": {
            split: {label: counts[split].get(label, 0) for label in OUTCOMES}
            for split in FAMILY_SPLITS
        },
        "independent_quality_rule": {
            "observed_fraction_min": 0.60,
            "relative_sensitivity_min": 0.50,
            "noise_level_max": 0.30,
            "event_coverage_min": 0.50,
            "usable_observations_min": 1,
            "note": "IB1 outcome-label oracle; separately implemented and intentionally distinct from the V3 generator thresholds.",
        },
        "measurement_model": {
            "description": "Simplified periodic-event statistic with varied observing windows, cadence, sensitivity, normalized noise, and a small false-alarm component.",
            "limitations": [
                "Not a physical simulator of TESS, Kepler, Gaia, or any other mission.",
                "Noise is not a validated model of correlated astronomical or instrument noise.",
                "Signal morphology is summarized by a scalar statistic rather than raw photometry.",
                "Labels are generated simulator truth and are not a substitute for expert-annotated astronomical data.",
            ],
        },
        "leakage_controls": {
            "physical_truth_in_public_evidence": False,
            "expected_label_in_public_evidence": False,
            "scenario_family_in_public_evidence": False,
            "partition_by_scenario_family": True,
            "public_evidence_records_shuffled": True,
            "ground_truth_loaded_only_after_assessment": True,
        },
    }
    manifest_path = output_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Generate the independent scenario-family benchmark IB1.")
    parser.add_argument("--per-family", type=int, default=250)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    output_dir = Path(args.output_dir) if args.output_dir else project_root / "data" / "benchmark" / "independent_v1"
    manifest = generate(output_dir, per_family=args.per_family, seed=args.seed)
    print(f"Generated {manifest['record_count']} evidence records ({manifest['dataset_version']})")
    print(f"Seed: {manifest['random_seed']}")
    print(f"Manifest: {output_dir / 'manifest.json'}")
    for split, counts in manifest["label_counts_by_partition"].items():
        print(f"{split}: {counts}")


if __name__ == "__main__":
    main()
