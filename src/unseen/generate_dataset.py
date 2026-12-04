
import argparse
import json
from pathlib import Path

import numpy as np


def read_arguments():
    parser = argparse.ArgumentParser(
        description="Generate THE UNSEEN synthetic astronomy benchmark V3."
    )
    parser.add_argument("--n", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def observation_is_adequate(
    observed_fraction,
    relative_sensitivity,
    noise_level,
    event_coverage,
):
    return (
        observed_fraction >= 0.65
        and relative_sensitivity >= 0.55
        and noise_level <= 0.25
        and event_coverage >= 0.55
    )


def generate_observation_conditions(rng):
    """
    Generate observation conditions independently of object presence.

    Approximately 60% of scenarios have adequate observations.
    This is a benchmark design choice, not an estimate of real survey rates.
    """

    # Start with an observation that satisfies all adequacy criteria.
    conditions = {
        "observed_fraction": float(rng.uniform(0.65, 1.00)),
        "relative_sensitivity": float(rng.uniform(0.55, 1.50)),
        "noise_level": float(rng.uniform(0.05, 0.25)),
        "event_coverage": float(rng.uniform(0.55, 1.00)),
    }

    # Deliberately generate a controlled mixture of adequate and
    # inadequate observations.
    if rng.random() < 0.60:
        return conditions

    # Inadequate observations fail one or two randomly selected criteria.
    dimensions = list(conditions.keys())
    failure_count = int(rng.integers(1, 3))
    failed_dimensions = rng.choice(
        dimensions,
        size=failure_count,
        replace=False,
    )

    failure_ranges = {
        "observed_fraction": (0.10, 0.649),
        "relative_sensitivity": (0.25, 0.549),
        "noise_level": (0.251, 0.65),
        "event_coverage": (0.05, 0.549),
    }

    for dimension in failed_dimensions:
        low, high = failure_ranges[dimension]
        conditions[dimension] = float(rng.uniform(low, high))

    return conditions


def classify_evidence(snr_proxy, adequate_observation, event_coverage):
    """
    Classify evidence using public observation measurements only.

    Evidence categories do not reveal hidden physical truth.
    """

    # A strong measured signal with sufficient event coverage
    # can be detected even if another observation condition is weak.
    if snr_proxy >= 3.0 and event_coverage >= 0.55:
        return "signal_detected"

    if not adequate_observation:
        return "missed_due_to_observation"

    if snr_proxy < 1.5:
        return "absence_supported_within_assumptions"

    return "inconclusive"


def generate_scenario(rng, index):
    # Hidden physical truth is generated independently.
    object_present = int(rng.random() < 0.5)

    # Observation conditions are also generated independently.
    conditions = generate_observation_conditions(rng)

    observed_fraction = conditions["observed_fraction"]
    relative_sensitivity = conditions["relative_sensitivity"]
    noise_level = conditions["noise_level"]
    event_coverage = conditions["event_coverage"]

    # Intrinsic signal strength is zero when the object is absent.
    if object_present:
        signal_strength = float(
            rng.lognormal(mean=-0.2, sigma=0.7)
        )
    else:
        signal_strength = 0.0

    # Simplified synthetic measurement model.
    # This is NOT a validated TESS instrument simulator.
    expected_snr = (
        signal_strength
        * relative_sensitivity
        * np.sqrt(observed_fraction)
        * event_coverage
        * 1.2
        / noise_level
    )

    # Random measurement error allows false positives and false negatives.
    measurement_noise = float(
        rng.normal(loc=0.0, scale=0.9)
    )

    measured_snr = max(
        0.0,
        expected_snr + measurement_noise,
    )

    adequate = observation_is_adequate(
        observed_fraction,
        relative_sensitivity,
        noise_level,
        event_coverage,
    )

    evidence_label = classify_evidence(
        measured_snr,
        adequate,
        event_coverage,
    )

    scenario_id = f"UNSEEN-{index:06d}"

    public_record = {
        "scenario_id": scenario_id,
        "domain": "time_domain_astronomy",
        "observed_fraction": round(observed_fraction, 5),
        "relative_sensitivity": round(relative_sensitivity, 5),
        "noise_level": round(noise_level, 5),
        "event_coverage": round(event_coverage, 5),
        "snr_proxy": round(measured_snr, 5),
        "observation_note": (
            "Synthetic observation with simulated measurement uncertainty."
        ),
    }

    hidden_record = {
        "scenario_id": scenario_id,
        "object_present": object_present,
        "signal_strength": round(signal_strength, 5),
        "adequate_observation": adequate,
        "label": evidence_label,
    }

    return public_record, hidden_record


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record) + "\n")


def main():
    args = read_arguments()

    if args.n < 1:
        raise ValueError("The number of scenarios must be positive.")

    rng = np.random.default_rng(args.seed)

    base = Path(__file__).resolve().parents[2]
    output_dir = base / "data" / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)

    public_records = []
    hidden_records = []

    for index in range(1, args.n + 1):
        public, hidden = generate_scenario(rng, index)

        public_records.append(public)
        hidden_records.append(hidden)

    write_jsonl(
        output_dir / "scenarios.jsonl",
        public_records,
    )

    write_jsonl(
        output_dir / "labels.jsonl",
        hidden_records,
    )

    label_counts = {}

    for record in hidden_records:
        label = record["label"]
        label_counts[label] = label_counts.get(label, 0) + 1

    present_count = sum(
        record["object_present"]
        for record in hidden_records
    )

    adequate_count = sum(
        record["adequate_observation"]
        for record in hidden_records
    )

    print("\n======= THE UNSEEN GENERATOR V3 =======")
    print(f"Generated scenarios: {args.n}")
    print(f"Random seed: {args.seed}")

    print(
        f"Objects present: {present_count} "
        f"({present_count / args.n * 100:.1f}%)"
    )
    print(
        f"Objects absent: {args.n - present_count} "
        f"({(args.n - present_count) / args.n * 100:.1f}%)"
    )

    print(
        f"\nAdequate observations: {adequate_count} "
        f"({adequate_count / args.n * 100:.1f}%)"
    )
    print(
        f"Inadequate observations: {args.n - adequate_count} "
        f"({(args.n - adequate_count) / args.n * 100:.1f}%)"
    )

    print("\nEvidence label distribution:")

    for label in sorted(label_counts):
        count = label_counts[label]
        percentage = count / args.n * 100
        print(f"{label}: {count} ({percentage:.1f}%)")

    print("\nOutput files:")
    print(output_dir / "scenarios.jsonl")
    print(output_dir / "labels.jsonl")

    print("\n=======================================")


if __name__ == "__main__":
    main()
