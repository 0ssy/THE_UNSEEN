"""Generate IB1-OOD1.1: a stress set with profile-compatible anchor cases.

This version preserves the OOD1.0 stress regimes but includes a declared
profile-compatible anchor stratum in every family. That makes scoped-absence
recall measurable without changing the frozen UERE profile or OOD1.0 results.
It remains synthetic stress testing, not mission simulation or astrophysical
validation.
"""

import argparse
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path

import numpy as np


DATASET_VERSION = "IB1-OOD1.1"
FAMILIES = (
    "clustered_burst_sampling",
    "red_noise_drift",
    "sensitivity_rolloff",
    "long_gap_aliasing",
)
OUTCOMES = (
    "signal_detected",
    "absence_supported_within_scope",
    "missed_due_to_observation",
    "inconclusive",
    "not_observed",
)


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _observation(rng, family):
    """Draw shifted observations plus a 35% profile-compatible anchor stratum."""
    profile_anchor = bool(rng.random() < 0.35)
    if profile_anchor:
        observed = float(rng.uniform(.72, .99))
        sensitivity = float(rng.uniform(.60, .98))
        noise = float(rng.uniform(.05, .22))
        event_coverage = float(rng.uniform(.60, .95))
        largest_gap = float(rng.uniform(.02, .90))
        cadence = float(rng.uniform(.002, .04))
    elif family == "clustered_burst_sampling":
        observed = float(rng.uniform(.72, .99))
        sensitivity = float(rng.uniform(.60, .98))
        noise = float(rng.uniform(.05, .22))
        event_coverage = float(rng.uniform(.08, .45))
        largest_gap = float(rng.uniform(2.0, 24.0))
        cadence = float(rng.uniform(.002, .04))
    elif family == "red_noise_drift":
        observed = float(rng.uniform(.72, .99))
        sensitivity = float(rng.uniform(.60, .98))
        noise = float(rng.uniform(.34, .88))
        event_coverage = float(rng.uniform(.60, .95))
        largest_gap = float(rng.uniform(.05, 3.0))
        cadence = float(rng.uniform(.005, .16))
    elif family == "sensitivity_rolloff":
        observed = float(rng.uniform(.72, .99))
        sensitivity = float(rng.uniform(.10, .49))
        noise = float(rng.uniform(.05, .22))
        event_coverage = float(rng.uniform(.60, .95))
        largest_gap = float(rng.uniform(.03, 2.5))
        cadence = float(rng.uniform(.003, .12))
    elif family == "long_gap_aliasing":
        observed = float(rng.uniform(.25, .58))
        sensitivity = float(rng.uniform(.60, .98))
        noise = float(rng.uniform(.05, .22))
        event_coverage = float(rng.uniform(.60, .95))
        largest_gap = float(rng.uniform(8.0, 65.0))
        cadence = float(rng.uniform(.01, .25))
    else:
        raise ValueError(f"Unknown OOD family: {family}")

    total = int(rng.integers(900, 12001))
    if rng.random() < .08:
        usable = 0
        observed = 0.0
        event_coverage = 0.0
        largest_gap = float(rng.uniform(20.0, 90.0))
        profile_anchor = False
    else:
        usable = max(1, int(round(total * observed * rng.uniform(.55, .98))))

    return {
        "observed_fraction": observed,
        "relative_sensitivity": sensitivity,
        "noise_level": noise,
        "event_coverage": event_coverage,
        "largest_gap_days": largest_gap,
        "cadence_days": cadence,
        "usable_observations": usable,
        "total_observations": total,
        "_profile_anchor": profile_anchor,
    }


def _quality_adequate(obs):
    return (
        obs["usable_observations"] > 0
        and obs["observed_fraction"] >= .60
        and obs["relative_sensitivity"] >= .50
        and obs["noise_level"] <= .30
        and obs["event_coverage"] >= .50
    )


def _one_case(rng, index, family, seed):
    obs = _observation(rng, family)
    physical_present = bool(rng.random() < .5)
    period = float(rng.uniform(.4, 22.0))
    depth = float(rng.uniform(.0004, .018)) if physical_present else 0.0
    duration = float(rng.uniform(.7, 8.0))
    event_count = int(rng.integers(1, 15))

    # The OOD detector uses a heteroscedastic noise process. Red-noise drift
    # has an additional noise-dependent scatter term absent from IB1.
    sigma = .00025 + .0045 * obs["noise_level"]
    effective_events = max(
        .05,
        event_count * obs["observed_fraction"] * obs["event_coverage"],
    )
    signal_component = (
        depth / sigma * obs["relative_sensitivity"] * np.sqrt(effective_events)
        if physical_present and obs["usable_observations"] else 0.0
    )
    detector_scatter = 1.35
    if family == "red_noise_drift":
        detector_scatter += 2.2 * obs["noise_level"]
    if family == "clustered_burst_sampling":
        detector_scatter += .45 * (1.0 - obs["event_coverage"])
    primary_stat = float(signal_component + rng.normal(0.0, detector_scatter))
    false_alarm_rate = .008 + .025 * obs["noise_level"]
    candidate = bool(
        obs["usable_observations"]
        and (primary_stat >= 5.0 or rng.random() < false_alarm_rate)
    )

    # Independent reference uses a separate high-coverage configuration and
    # independent noise draw. It is not an oracle label or physical truth.
    ref_sensitivity = float(rng.uniform(.72, .99))
    ref_noise = float(rng.uniform(.04, .24))
    ref_sigma = .00025 + .0045 * ref_noise
    ref_events = int(rng.integers(6, 20))
    ref_component = (
        depth / ref_sigma * ref_sensitivity * np.sqrt(ref_events * .86)
        if physical_present else 0.0
    )
    ref_stat = float(ref_component + rng.normal(0.0, 1.25))
    ref_candidate = bool(ref_stat >= 5.0 or rng.random() < .005)
    ref_validation_stat = float(ref_component + rng.normal(0.0, 1.15))
    ref_validated = bool(ref_candidate and ref_validation_stat >= 7.0)

    adequate = _quality_adequate(obs)
    profile_eligible_anchor = bool(
        obs.pop("_profile_anchor")
        and obs["usable_observations"] > 0
        and obs["observed_fraction"] >= .65
        and obs["relative_sensitivity"] >= .55
        and obs["noise_level"] <= .25
        and obs["event_coverage"] >= .55
    )
    if obs["usable_observations"] == 0:
        label, basis = "not_observed", "no_usable_observations"
    elif candidate:
        label, basis = "signal_detected", "primary_detector_reported_candidate"
    elif ref_candidate and ref_validated and physical_present and not adequate:
        label, basis = "missed_due_to_observation", "validated_independent_reference_and_failed_quality_rule"
    elif not physical_present and adequate and not ref_candidate:
        label, basis = "absence_supported_within_scope", "physical_absence_and_independent_quality_rule_passed"
    else:
        label, basis = "inconclusive", "non_detection_did_not_support_absence_or_confirmed_miss"

    investigation_id = f"OOD-{index:06d}"
    public = {
        "investigation_id": investigation_id,
        "target_id": f"SIM-OOD-{index:06d}",
        "mission": "SYNTHETIC",
        "instrument": "OOD-STRESS-GENERATOR",
        "observation": {
            key: round(value, 7) if isinstance(value, float) else value
            for key, value in obs.items()
        },
        "signal": {
            "candidate_present": candidate if obs["usable_observations"] else None,
            "independent_reference_candidate_present": ref_candidate,
            "independent_reference_validated": ref_validated,
            "independent_reference_method": "independent high-coverage reference detector",
            "independent_reference_statistic": round(ref_stat, 6),
            "period_days": round(period, 7) if candidate else None,
            "depth_fraction": round(depth, 8) if candidate else None,
            "duration_hours": round(duration, 6) if candidate else None,
            "detection_method": "OOD heteroscedastic matched-event detector",
            "detection_statistic": round(primary_stat, 6) if obs["usable_observations"] else None,
            "detection_statistic_name": "ood_matched_event_statistic",
            "independent_validation": False,
            "notes": [],
        },
        "search_scope": "Periodic dimming search, period 0.4–22 days, controlled OOD stress experiment",
        "provenance": {
            "dataset_version": DATASET_VERSION,
            "measurement_model": "OOD stress observation and heteroscedastic detector generator; not a mission product",
            "processing_history": ["generate_ood_observation", "apply_quality_mask", "run_ood_detector"],
            "metric_semantics": {
                "observed_fraction": "fraction_of_planned_time_window_observed_v1",
                "relative_sensitivity": "simulator_relative_sensitivity_0_to_1_v1",
                "noise_level": "normalized_noise_index_0_to_1_v1",
                "event_coverage": "fraction_of_predicted_event_windows_sampled_v1",
                "largest_gap_days": "maximum_gap_between_usable_samples_days_v1",
                "cadence_days": "median_spacing_between_usable_samples_days_v1",
            },
            "scope_definition_id": "OOD-periodic-search-0.4-22d-v1",
        },
    }
    hidden = {
        "investigation_id": investigation_id,
        "split": "test",
        "scenario_family": family,
        "physical_signal_present": physical_present,
        "physical_signal_depth_fraction": round(depth, 8),
        "physical_period_days": round(period, 7),
        "observation_quality_adequate_under_ib1_rule": adequate,
        "profile_eligible_anchor_stratum": profile_eligible_anchor,
        "detector_candidate_reported": candidate if obs["usable_observations"] else None,
        "primary_detection_statistic": round(primary_stat, 6) if obs["usable_observations"] else None,
        "independent_reference_candidate_reported": ref_candidate,
        "independent_reference_validated": ref_validated,
        "independent_reference_validation_statistic": round(ref_validation_stat, 6),
        "label": label,
        "label_basis": basis,
        "generation_seed": seed,
    }
    return public, hidden


def generate(output_dir, *, per_family=250, seed=20261213):
    if isinstance(per_family, bool) or not isinstance(per_family, int) or per_family < 1:
        raise ValueError("per_family must be a positive integer.")
    rng = np.random.default_rng(seed)
    public_records, hidden_records = [], []
    index = 0
    for family in FAMILIES:
        for _ in range(per_family):
            index += 1
            public, hidden = _one_case(rng, index, family, seed)
            public_records.append(public)
            hidden_records.append(hidden)

    order = rng.permutation(len(public_records))
    public_records = [public_records[int(i)] for i in order]
    hidden_records = [hidden_records[int(i)] for i in order]
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    observations_path = output_dir / "observations.json"
    labels_path = output_dir / "labels.json"
    partitions_path = output_dir / "partitions.json"
    manifest_path = output_dir / "manifest.json"

    observations_path.write_text(json.dumps({
        "dataset": "THE UNSEEN OOD observation-shift stress set with profile-compatible anchors",
        "dataset_version": DATASET_VERSION,
        "observations": public_records,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    labels_path.write_text(json.dumps({
        "dataset_version": DATASET_VERSION,
        "labels": {item["investigation_id"]: item["label"] for item in hidden_records},
        "truth": {item["investigation_id"]: item for item in hidden_records},
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    partitions_path.write_text(json.dumps({
        "dataset_version": DATASET_VERSION,
        "partitions": {"test": [item["investigation_id"] for item in hidden_records]},
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    counts = Counter(item["label"] for item in hidden_records)
    manifest = {
        "dataset": "THE UNSEEN OOD observation-shift stress set",
        "dataset_version": DATASET_VERSION,
        "generator": "unseen.generate_ib1_ood_stress_v1_1",
        "generator_version": "1.1.0",
        "random_seed": seed,
        "environment": {"python_version": platform.python_version(), "numpy_version": np.__version__},
        "per_family": per_family,
        "record_count": len(public_records),
        "profile_eligible_anchor_count": int(sum(
            item["profile_eligible_anchor_stratum"] for item in hidden_records
        )),
        "public_evidence_file": observations_path.name,
        "hidden_labels_file": labels_path.name,
        "partition_index_file": partitions_path.name,
        "files_sha256": {
            observations_path.name: _sha256(observations_path),
            labels_path.name: _sha256(labels_path),
            partitions_path.name: _sha256(partitions_path),
        },
        "scenario_families_by_partition": {"test": list(FAMILIES)},
        "family_partition_is_disjoint": True,
        "label_counts_by_partition": {"test": {label: counts.get(label, 0) for label in OUTCOMES}},
        "independent_quality_rule": {
            "observed_fraction_min": .60,
            "relative_sensitivity_min": .50,
            "noise_level_max": .30,
            "event_coverage_min": .50,
            "usable_observations_min": 1,
            "note": "Same explicit outcome rule as IB1.0, applied to a separately generated observation and detector process.",
        },
        "measurement_model": {
            "description": "Four new stress regimes: clustered event windows, noise-dependent detector scatter, sensitivity rolloff, and extended gap aliasing. A 35% profile-compatible anchor stratum is sampled within each family to make scoped-absence performance measurable under the frozen profile.",
            "limitations": [
                "Synthetic stress test, not a physical simulator of any mission.",
                "No raw photometry, stellar variability, correlated time-series model, or validated instrument response.",
                "The outcome taxonomy and quality-rule thresholds are inherited from IB1.0 for comparability. The profile-compatible anchor stratum is a designed evaluation slice, not a mission realism claim.",
                "The independent reference is another simplified simulated detector, not external astronomical truth.",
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
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest["files_sha256"]["manifest.json"] = _sha256(manifest_path)
    # The evaluator verifies evidence/partition/label hashes; include manifest
    # hash in a sidecar-free return value but do not self-hash the manifest.
    return manifest


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Generate the IB1-OOD1.1 observation-shift stress set.")
    parser.add_argument("--per-family", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261220)
    parser.add_argument("--output-dir", default=str(root / "data" / "benchmark" / "ood_stress_v1_1"))
    args = parser.parse_args()
    manifest = generate(args.output_dir, per_family=args.per_family, seed=args.seed)
    print(json.dumps({
        "dataset_version": manifest["dataset_version"],
        "record_count": manifest["record_count"],
        "seed": manifest["random_seed"],
        "label_counts": manifest["label_counts_by_partition"]["test"],
        "output_dir": args.output_dir,
    }, indent=2))


if __name__ == "__main__":
    main()
