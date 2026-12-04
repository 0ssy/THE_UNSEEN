
"""Cost-aware follow-up strategy evaluation for THE UNSEEN V3.

Compares:
1. Random selection of a deficient dimension.
2. Largest normalized deficiency first.
3. Improving all deficient dimensions simultaneously.

Includes intervention costs, limited budgets, and imperfect outcomes.
This is a synthetic experiment, not a physical astronomy simulator.
"""

import json
import random
from pathlib import Path
from collections import Counter


RANDOM_SEED = 42
MAX_ROUNDS = 4
OBSERVATION_BUDGET = 8.0

# Illustrative intervention costs, not real telescope prices.
COSTS = {
    "coverage": 2.0,
    "sensitivity": 3.0,
    "noise": 2.5,
    "event_coverage": 1.5,
}

# Probability that an attempted intervention improves its dimension.
SUCCESS_PROBABILITY = {
    "coverage": 0.80,
    "sensitivity": 0.70,
    "noise": 0.75,
    "event_coverage": 0.85,
}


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
    return all(
        gap == 0
        for gap in calculate_gaps(case).values()
    )


def apply_improvement(case, dimension, rng):
    """Attempt one imperfect intervention."""

    if rng.random() >= SUCCESS_PROBABILITY[dimension]:
        return False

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

    return True


def run_strategy(scenarios, strategy):
    rng = random.Random(RANDOM_SEED)

    results = {
        "initially_adequate": 0,
        "initially_inadequate": 0,
        "successful": 0,
        "unsuccessful": 0,
        "total_cost": 0.0,
        "attempted_interventions": 0,
        "successful_interventions": 0,
        "budget_exhausted": 0,
        "rounds": Counter(),
    }

    for original in scenarios:
        case = dict(original)
        budget = OBSERVATION_BUDGET
        rounds_used = 0

        if observation_is_adequate(case):
            results["initially_adequate"] += 1
            continue

        results["initially_inadequate"] += 1

        for round_number in range(1, MAX_ROUNDS + 1):
            gaps = calculate_gaps(case)

            deficient = {
                dimension: gap
                for dimension, gap in gaps.items()
                if gap > 0
            }

            if not deficient:
                break

            if strategy == "random":
                selected = [
                    rng.choice(list(deficient.keys()))
                ]

            elif strategy == "largest":
                selected = [
                    max(deficient, key=deficient.get)
                ]

            elif strategy == "all":
                selected = list(deficient.keys())

            else:
                raise ValueError("Unknown strategy.")

            # Check available budget before attempting interventions.
            affordable = [
                dimension
                for dimension in selected
                if COSTS[dimension] <= budget
            ]

            if not affordable:
                results["budget_exhausted"] += 1
                break

            attempted_this_round = False

            for dimension in affordable:
                cost = COSTS[dimension]

                if cost > budget:
                    continue

                budget -= cost
                results["total_cost"] += cost
                results["attempted_interventions"] += 1
                attempted_this_round = True

                success = apply_improvement(
                    case, dimension, rng
                )

                if success:
                    results["successful_interventions"] += 1

            if attempted_this_round:
                rounds_used += 1

            if observation_is_adequate(case):
                break

        results["rounds"][rounds_used] += 1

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

    average_cost = (
        results["total_cost"] / total
        if total else 0
    )

    print(f"\n--- {name} ---")
    print(f"Initially inadequate: {total}")
    print(f"Successful: {results['successful']}")
    print(f"Unsuccessful: {results['unsuccessful']}")
    print(f"Success rate: {success_rate:.2f}%")
    print(f"Total intervention cost: {results['total_cost']:.2f}")
    print(f"Average cost per inadequate scenario: {average_cost:.2f}")
    print(f"Interventions attempted: {results['attempted_interventions']}")
    print(f"Successful interventions: {results['successful_interventions']}")
    print(f"Budget exhausted: {results['budget_exhausted']}")


def main():
    base = Path(__file__).resolve().parents[2]
    data_path = base / "data" / "processed" / "scenarios.jsonl"

    scenarios = read_jsonl(data_path)

    print("\n======= THE UNSEEN V3 COST-AWARE EVALUATION =======")
    print(f"Evaluation scenarios: {len(scenarios)}")
    print(f"Random seed: {RANDOM_SEED}")
    print(f"Observation budget per scenario: {OBSERVATION_BUDGET}")
    print(f"Maximum rounds: {MAX_ROUNDS}")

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

    print("\n======= FINAL STRATEGY COMPARISON =======")
    print(
        f"{'Strategy':<34}"
        f"{'Success':<13}"
        f"{'Total Cost':<13}"
        f"{'Avg Cost':<12}"
    )

    for name, results in all_results.items():
        total = results["initially_inadequate"]

        success_rate = (
            results["successful"] / total * 100
            if total else 0
        )

        average_cost = (
            results["total_cost"] / total
            if total else 0
        )

        print(
            f"{name:<34}"
            f"{success_rate:<13.2f}"
            f"{results['total_cost']:<13.2f}"
            f"{average_cost:<12.2f}"
        )

    print("\n=========================================")


if __name__ == "__main__":
    main()
