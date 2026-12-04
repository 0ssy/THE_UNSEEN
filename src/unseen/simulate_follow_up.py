
"""Simulate follow-up observation improvements for THE UNSEEN V3.

This is a synthetic experiment, not a physical astronomy simulator.
It uses public observation metadata only.
"""

import json
from pathlib import Path
from collections import Counter

from unseen.next_observation import recommend_next_observation


def read_jsonl(path):
    with path.open("r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def observation_is_adequate(case):
    return (
        float(case["observed_fraction"]) >= 0.65
        and float(case["relative_sensitivity"]) >= 0.55
        and float(case["noise_level"]) <= 0.25
        and float(case["event_coverage"]) >= 0.55
    )


def simulate_improvement(case, dimension):
    improved = dict(case)

    if dimension == "coverage":
        improved["observed_fraction"] = max(
            float(case["observed_fraction"]), 0.80
        )

    elif dimension == "sensitivity":
        improved["relative_sensitivity"] = max(
            float(case["relative_sensitivity"]), 0.75
        )

    elif dimension == "noise":
        improved["noise_level"] = min(
            float(case["noise_level"]), 0.15
        )

    elif dimension == "event_coverage":
        improved["event_coverage"] = max(
            float(case["event_coverage"]), 0.75
        )

    return improved


def main():
    base = Path(__file__).resolve().parents[2]
    data_path = base / "data" / "processed" / "scenarios.jsonl"

    scenarios = read_jsonl(data_path)

    counts = Counter()
    original_adequate = 0
    improved_adequate = 0
    successful_improvements = 0
    failed_improvements = 0

    print("\n======= THE UNSEEN V3 FOLLOW-UP SIMULATION =======")

    for case in scenarios:
        original_status = observation_is_adequate(case)

        if original_status:
            original_adequate += 1
            continue

        counts["inadequate_scenarios"] += 1

        recommendation = recommend_next_observation(case)
        dimension = recommendation["recommended_dimension"]

        counts[f"recommended_{dimension}"] += 1

        if dimension in (
            "coverage",
            "sensitivity",
            "noise",
            "event_coverage",
        ):
            improved = simulate_improvement(case, dimension)
            counts["observation_improvements_applied"] += 1
        else:
            # Adequate-condition actions do not apply here.
            failed_improvements += 1
            continue

        if observation_is_adequate(improved):
            improved_adequate += 1
            successful_improvements += 1
        else:
            failed_improvements += 1

    total_inadequate = counts["inadequate_scenarios"]
    applied = counts["observation_improvements_applied"]

    print(f"Total scenarios: {len(scenarios)}")
    print(f"Initially adequate: {original_adequate}")
    print(f"Initially inadequate: {total_inadequate}")
    print(f"Improvements applied: {applied}")
    print(f"Successful improvements: {successful_improvements}")
    print(f"Unsuccessful improvements: {failed_improvements}")

    if applied:
        print(
            "Improvement success rate: "
            f"{successful_improvements / applied:.2%}"
        )

    print("\n--- Recommendation distribution ---")

    for key, value in sorted(counts.items()):
        if key.startswith("recommended_"):
            print(f"{key.replace('recommended_', '')}: {value}")

    print("\n--- Adequacy outcome ---")
    print(f"Initially adequate: {original_adequate}")
    print(f"Newly adequate after follow-up: {improved_adequate}")

    print("\n==================================================")


if __name__ == "__main__":
    main()
