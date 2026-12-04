
"""Compare three follow-up strategies for THE UNSEEN V3.

Strategies:
1. Randomly select one deficient observation dimension.
2. Select the dimension with the largest normalized deficiency.
3. Improve all deficient dimensions simultaneously.

This is a synthetic experiment, not a physical astronomy simulator.
"""

import json
import random
from pathlib import Path
from collections import Counter


MAX_STEPS = 4
RANDOM_SEED = 42


def read_jsonl(path):
    with path.open("r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def calculate_gaps(case):
    return {
        "coverage": max(
            0.0,
            (0.65 - float(case["observed_fraction"])) / 0.65
        ),
        "sensitivity": max(
            0.0,
            (0.55 - float(case["relative_sensitivity"])) / 0.55
        ),
        "noise": max(
            0.0,
            (float(case["noise_level"]) - 0.25) / 0.25
        ),
        "event_coverage": max(
            0.0,
            (0.55 - float(case["event_coverage"])) / 0.55
        ),
    }


def observation_is_adequate(case):
    return all(gap == 0 for gap in calculate_gaps(case).values())


def improve_dimension(case, dimension):
    if dimension == "coverage":
        case["observed_fraction"] = max(
            float(case["observed_fraction"]), 0.80
        )

    elif dimension == "sensitivity":
        case["relative_sensitivity"] = max(
            float(case["relative_sensitivity"]), 0.75
        )

    elif dimension == "noise":
        case["noise_level"] = min(
            float(case["noise_level"]), 0.15
        )

    elif dimension == "event_coverage":
        case["event_coverage"] = max(
            float(case["event_coverage"]), 0.75
        )


def run_strategy(scenarios, strategy):
    rng = random.Random(RANDOM_SEED)

    results = {
        "initially_adequate": 0,
        "initially_inadequate": 0,
        "successful": 0,
        "unsuccessful": 0,
        "total_interventions": 0,
        "steps": Counter(),
    }

    for original in scenarios:
        case = dict(original)

        if observation_is_adequate(case):
            results["initially_adequate"] += 1
            continue

        results["initially_inadequate"] += 1
        steps_used = 0

        for step in range(1, MAX_STEPS + 1):
            gaps = calculate_gaps(case)

            deficient = {
                dimension: gap
                for dimension, gap in gaps.items()
                if gap > 0
            }

            if not deficient:
                break

            if strategy == "random":
                selected = rng.choice(list(deficient.keys()))
                improve_dimension(case, selected)

            elif strategy == "largest":
                selected = max(
                    deficient,
                    key=deficient.get
                )
                improve_dimension(case, selected)

            elif strategy == "all":
                for dimension in deficient:
                    improve_dimension(case, dimension)

            steps_used += 1
            results["total_interventions"] += (
                len(deficient) if strategy == "all" else 1
            )

        results["steps"][steps_used] += 1

        if observation_is_adequate(case):
            results["successful"] += 1
        else:
            results["unsuccessful"] += 1

    return results


def display_results(name, results):
    total = results["initially_inadequate"]

    success_rate = (
        results["successful"] / total * 100
        if total else 0
    )

    average_interventions = (
        results["total_interventions"] / total
        if total else 0
    )

    print(f"\n--- {name} ---")
    print(f"Initially adequate: {results['initially_adequate']}")
    print(f"Initially inadequate: {total}")
    print(f"Successful: {results['successful']}")
    print(f"Unsuccessful: {results['unsuccessful']}")
    print(f"Success rate: {success_rate:.2f}%")
    print(f"Total interventions: {results['total_interventions']}")
    print(f"Average interventions per inadequate scenario: "
          f"{average_interventions:.2f}")

    print("Scenarios by number of steps:")

    for step in range(MAX_STEPS + 1):
        print(f"  {step} steps: {results['steps'][step]}")


def main():
    base = Path(__file__).resolve().parents[2]
    data_path = base / "data" / "processed" / "scenarios.jsonl"

    scenarios = read_jsonl(data_path)

    print("\n======= THE UNSEEN V3 STRATEGY COMPARISON =======")
    print(f"Evaluation scenarios: {len(scenarios)}")
    print(f"Random seed: {RANDOM_SEED}")
    print(f"Maximum sequential steps: {MAX_STEPS}")

    strategies = [
        ("Random selection", "random"),
        ("Largest deficiency first", "largest"),
        ("All deficiencies simultaneously", "all"),
    ]

    all_results = {}

    for name, strategy in strategies:
        results = run_strategy(scenarios, strategy)
        all_results[name] = results
        display_results(name, results)

    print("\n======= FINAL COMPARISON =======")
    print(
        f"{'Strategy':<34}"
        f"{'Success':<13}"
        f"{'Interventions':<16}"
        f"{'Avg./Case':<12}"
    )

    for name, results in all_results.items():
        total = results["initially_inadequate"]

        success_rate = (
            results["successful"] / total * 100
            if total else 0
        )

        average = (
            results["total_interventions"] / total
            if total else 0
        )

        print(
            f"{name:<34}"
            f"{success_rate:<13.2f}"
            f"{results['total_interventions']:<16}"
            f"{average:<12.2f}"
        )

    print("\n=================================")


if __name__ == "__main__":
    main()
