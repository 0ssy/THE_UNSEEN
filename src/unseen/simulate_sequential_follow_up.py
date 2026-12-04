
"""Sequential follow-up observation simulation for THE UNSEEN V3.

Simulates repeated improvements to inadequate observation conditions.
This is a synthetic decision experiment, not a physical astronomy simulator.
"""

import json
from pathlib import Path
from collections import Counter

from unseen.next_observation import recommend_next_observation


MAX_STEPS = 4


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

    initially_adequate = 0
    initially_inadequate = 0
    successful_after_sequential = 0
    unsuccessful_after_sequential = 0
    total_steps = 0

    print("\n======= THE UNSEEN V3 SEQUENTIAL FOLLOW-UP =======")

    for case in scenarios:
        current = dict(case)

        if observation_is_adequate(current):
            initially_adequate += 1
            continue

        initially_inadequate += 1
        steps_used = 0

        for step in range(MAX_STEPS):
            if observation_is_adequate(current):
                break

            recommendation = recommend_next_observation(current)
            dimension = recommendation["recommended_dimension"]

            if dimension not in (
                "coverage",
                "sensitivity",
                "noise",
                "event_coverage",
            ):
                break

            current = simulate_improvement(current, dimension)
            counts[f"step_{step + 1}"] += 1
            counts[f"dimension_{dimension}"] += 1

            steps_used += 1
            total_steps += 1

        if observation_is_adequate(current):
            successful_after_sequential += 1
        else:
            unsuccessful_after_sequential += 1

        counts[f"steps_used_{steps_used}"] += 1

    print(f"Total scenarios: {len(scenarios)}")
    print(f"Initially adequate: {initially_adequate}")
    print(f"Initially inadequate: {initially_inadequate}")
    print(f"Maximum follow-up steps: {MAX_STEPS}")
    print(f"Total simulated improvements: {total_steps}")

    print("\n--- Sequential improvement outcomes ---")
    print(f"Successful: {successful_after_sequential}")
    print(f"Still inadequate: {unsuccessful_after_sequential}")

    if initially_inadequate:
        print(
            "Sequential improvement success rate: "
            f"{successful_after_sequential / initially_inadequate:.2%}"
        )

    print("\n--- Improvements by step ---")

    for step in range(1, MAX_STEPS + 1):
        print(f"Step {step}: {counts[f'step_{step}']}")

    print("\n--- Improvement dimensions ---")

    for key, value in sorted(counts.items()):
        if key.startswith("dimension_"):
            print(f"{key.replace('dimension_', '')}: {value}")

    print("\n--- Number of steps required ---")

    for step_count in range(1, MAX_STEPS + 1):
        print(
            f"{step_count} steps: "
            f"{counts[f'steps_used_{step_count}']}"
        )

    print("\n==================================================")


if __name__ == "__main__":
    main()
