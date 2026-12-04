
import argparse
import json
from pathlib import Path

import numpy as np


CLASSES = [
    "signal_detected",
    "missed_due_to_observation",
    "absence_supported_within_assumptions",
    "inconclusive",
]


def make_case(rng, idx, scenario_type):
    # Generate observation characteristics and measured evidence.
    # These determine the public evidence category.

    if scenario_type == "signal_detected":
        coverage = float(rng.uniform(0.75, 1.0))
        sensitivity = float(rng.uniform(0.70, 1.0))
        noise = float(rng.uniform(0.03, 0.15))
        event_coverage = float(rng.uniform(0.65, 1.0))
        snr = float(rng.uniform(3.2, 8.0))

        # Most, but not all, strong candidates are genuine.
        object_present = bool(rng.random() < 0.95)

    elif scenario_type == "missed_due_to_observation":
        coverage = float(rng.uniform(0.15, 0.60))
        sensitivity = float(rng.uniform(0.15, 0.60))
        noise = float(rng.uniform(0.19, 0.35))
        event_coverage = float(rng.uniform(0.0, 0.70))
        snr = float(rng.uniform(1.5, 2.9))

        object_present = bool(rng.random() < 0.65)

    elif scenario_type == "absence_supported_within_assumptions":
        coverage = float(rng.uniform(0.75, 1.0))
        sensitivity = float(rng.uniform(0.70, 1.0))
        noise = float(rng.uniform(0.03, 0.15))
        event_coverage = float(rng.uniform(0.70, 1.0))
        snr = float(rng.uniform(0.0, 0.7))

        object_present = bool(rng.random() < 0.05)

    else:
        coverage = float(rng.uniform(0.35, 0.95))
        sensitivity = float(rng.uniform(0.30, 0.90))
        noise = float(rng.uniform(0.08, 0.30))
        event_coverage = float(rng.uniform(0.20, 0.90))
        snr = float(rng.uniform(0.8, 2.8))

        object_present = bool(rng.random() < 0.50)

    # Hidden physical properties.
    signal_strength = (
        float(rng.uniform(0.05, 0.55))
        if object_present
        else 0.0
    )

    adequate = (
        coverage >= 0.65
        and sensitivity >= 0.55
        and noise <= 0.18
    )

    # Evidence classification is derived from public observations only.
    if (
        adequate
        and event_coverage >= 0.55
        and snr >= 3.0
    ):
        label = "signal_detected"

    elif not adequate and snr >= 1.5:
        label = "missed_due_to_observation"

    elif adequate and snr < 0.8:
        label = "absence_supported_within_assumptions"

    else:
        label = "inconclusive"

    public = {
        "scenario_id": f"UNSEEN-SYN-{idx:05d}",
        "domain": "synthetic_time_domain_astronomy",
        "observed_fraction": round(coverage, 4),
        "relative_sensitivity": round(sensitivity, 4),
        "noise_level": round(noise, 4),
        "event_coverage": round(event_coverage, 4),
        "snr_proxy": round(snr, 4),
        "observation_note": (
            "Synthetic observation summary. The measured signal "
            "is imperfect evidence and does not directly reveal "
            "the underlying astronomical state."
        ),
    }

    hidden = {
        "scenario_id": public["scenario_id"],
        "object_present": object_present,
        "signal_strength": round(signal_strength, 4),
        "adequate_observation": bool(adequate),
        "label": label,
    }

    return public, hidden


def main():
    parser = argparse.ArgumentParser(
        description="Generate THE UNSEEN controlled synthetic dataset."
    )

    parser.add_argument("--n", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)

    args = parser.parse_args()

    if args.n < 4:
        parser.error("--n must be at least 4 to represent all classes.")

    rng = np.random.default_rng(args.seed)

    # Balanced allocation, including when n is not divisible by four.
    scenario_types = np.resize(
        np.array(CLASSES, dtype=object),
        args.n
    )

    rng.shuffle(scenario_types)

    base = Path(__file__).resolve().parents[2]
    out = base / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)

    public_path = out / "scenarios.jsonl"
    labels_path = out / "labels.jsonl"

    class_counts = {label: 0 for label in CLASSES}

    with (
        public_path.open("w", encoding="utf-8") as public_file,
        labels_path.open("w", encoding="utf-8") as labels_file,
    ):
        for i, scenario_type in enumerate(scenario_types):
            public, hidden = make_case(rng, i, scenario_type)

            public_file.write(json.dumps(public) + "\n")
            labels_file.write(json.dumps(hidden) + "\n")

            class_counts[hidden["label"]] += 1

    print(f"\nGenerated {args.n} scenarios.")
    print(f"Public scenarios: {public_path}")
    print(f"Hidden labels: {labels_path}")

    print("\nActual evidence class distribution:")

    for label, count in class_counts.items():
        print(f"{label}: {count} ({count / args.n * 100:.1f}%)")

    print(
        "\nHidden astronomical truth remains separate. "
        "Never include labels.jsonl in agent inputs or submissions."
    )


if __name__ == "__main__":
    main()
