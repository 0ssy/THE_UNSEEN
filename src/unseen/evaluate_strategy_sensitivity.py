from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

SCENARIO_FILE = Path("data/processed/scenarios.jsonl")
OUTPUT_FILE = Path("data/processed/strategy_sensitivity_results.csv")

SEEDS = [11, 22, 33, 44, 55]
MAX_ROUNDS = 4

BUDGETS = [4.0, 8.0, 12.0]

COST_PROFILES = {
    "low_cost": {
        "coverage": 1.5,
        "sensitivity": 2.25,
        "noise": 1.875,
        "event_coverage": 1.125,
    },
    "base_cost": {
        "coverage": 2.0,
        "sensitivity": 3.0,
        "noise": 2.5,
        "event_coverage": 1.5,
    },
    "high_cost": {
        "coverage": 3.0,
        "sensitivity": 4.5,
        "noise": 3.75,
        "event_coverage": 2.25,
    },
}

SUCCESS_PROFILES = {
    "pessimistic": {
        "coverage": 0.65,
        "sensitivity": 0.55,
        "noise": 0.60,
        "event_coverage": 0.70,
    },
    "base": {
        "coverage": 0.80,
        "sensitivity": 0.70,
        "noise": 0.75,
        "event_coverage": 0.85,
    },
    "optimistic": {
        "coverage": 0.90,
        "sensitivity": 0.85,
        "noise": 0.88,
        "event_coverage": 0.92,
    },
}

THRESHOLDS = {
    "coverage": 0.65,
    "sensitivity": 0.55,
    "noise": 0.25,
    "event_coverage": 0.55,
}

IMPROVEMENT_TARGETS = {
    "coverage": 0.80,
    "sensitivity": 0.75,
    "noise": 0.15,
    "event_coverage": 0.75,
}

STRATEGIES = [
    "Random selection",
    "Largest deficiency first",
    "All deficiencies simultaneously",
]


# ---------------------------------------------------------
# DATA LOADING
# ---------------------------------------------------------

def load_scenarios() -> list[dict]:
    if not SCENARIO_FILE.exists():
        raise FileNotFoundError(
            f"Could not find {SCENARIO_FILE}. "
            "Generate the V3 dataset first."
        )

    scenarios = []

    with SCENARIO_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                scenarios.append(json.loads(line))

    if not scenarios:
        raise ValueError("The scenario file contains no scenarios.")

    required_fields = {
        "scenario_id",
        "observed_fraction",
        "relative_sensitivity",
        "noise_level",
        "event_coverage",
    }

    for index, scenario in enumerate(scenarios):
        missing = required_fields - scenario.keys()

        if missing:
            raise ValueError(
                f"Scenario {index} is missing fields: {sorted(missing)}"
            )

    return scenarios


# ---------------------------------------------------------
# OBSERVATION ADEQUACY
# ---------------------------------------------------------

def get_measurements(scenario: dict) -> dict:
    return {
        "coverage": float(scenario["observed_fraction"]),
        "sensitivity": float(scenario["relative_sensitivity"]),
        "noise": float(scenario["noise_level"]),
        "event_coverage": float(scenario["event_coverage"]),
    }


def find_deficiencies(measurements: dict) -> list[str]:
    deficiencies = []

    for dimension, threshold in THRESHOLDS.items():
        value = measurements[dimension]

        if dimension == "noise":
            deficient = value > threshold
        else:
            deficient = value < threshold

        if deficient:
            deficiencies.append(dimension)

    return deficiencies


def is_adequate(measurements: dict) -> bool:
    return len(find_deficiencies(measurements)) == 0


def normalized_gap(dimension: str, value: float) -> float:
    threshold = THRESHOLDS[dimension]

    if dimension == "noise":
        return max(0.0, (value - threshold) / threshold)

    return max(0.0, (threshold - value) / threshold)


# ---------------------------------------------------------
# FAIR RANDOM OUTCOMES
# ---------------------------------------------------------

def deterministic_random(*parts) -> float:
    """
    Generate a reproducible random value.

    The same seed, scenario, dimension and attempt number
    always produce the same outcome across strategies.
    """

    key = "|".join(str(part) for part in parts)
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()

    seed_value = int(digest[:16], 16)
    return random.Random(seed_value).random()


def intervention_succeeds(
    seed: int,
    scenario_id: str,
    dimension: str,
    attempt_number: int,
    probability: float,
) -> bool:

    outcome = deterministic_random(
        seed,
        scenario_id,
        dimension,
        attempt_number,
    )

    return outcome < probability


# ---------------------------------------------------------
# INTERVENTION
# ---------------------------------------------------------

def apply_intervention(
    measurements: dict,
    dimension: str,
) -> None:
    measurements[dimension] = IMPROVEMENT_TARGETS[dimension]


# ---------------------------------------------------------
# STRATEGY SELECTION
# ---------------------------------------------------------

def choose_dimension(
    strategy: str,
    deficiencies: list[str],
    measurements: dict,
    seed: int,
    scenario_id: str,
    round_number: int,
) -> str:

    if strategy == "Random selection":
        choice_index = int(
            deterministic_random(
                seed,
                scenario_id,
                "random_choice",
                round_number,
            ) * len(deficiencies)
        )

        choice_index = min(choice_index, len(deficiencies) - 1)
        return deficiencies[choice_index]

    if strategy == "Largest deficiency first":
        return max(
            deficiencies,
            key=lambda dimension: normalized_gap(
                dimension,
                measurements[dimension],
            ),
        )

    raise ValueError(f"Unknown strategy: {strategy}")


# ---------------------------------------------------------
# SINGLE SCENARIO SIMULATION
# ---------------------------------------------------------

def simulate_scenario(
    scenario: dict,
    strategy: str,
    seed: int,
    budget: float,
    costs: dict,
    probabilities: dict,
) -> dict:

    measurements = get_measurements(scenario)

    initially_adequate = is_adequate(measurements)

    if initially_adequate:
        return {
            "initially_inadequate": False,
            "successful": True,
            "cost": 0.0,
            "attempts": 0,
            "successful_interventions": 0,
            "budget_exhausted": False,
        }

    remaining_budget = budget
    total_cost = 0.0
    attempts = 0
    successful_interventions = 0

    # Track attempts separately for each dimension.
    # This keeps random outcomes comparable across strategies.
    dimension_attempts = defaultdict(int)

    scenario_id = str(scenario["scenario_id"])

    for round_number in range(MAX_ROUNDS):

        deficiencies = find_deficiencies(measurements)

        if not deficiencies:
            break

        if strategy == "All deficiencies simultaneously":
            selected_dimensions = sorted(deficiencies)

        else:
            selected_dimensions = [
                choose_dimension(
                    strategy=strategy,
                    deficiencies=deficiencies,
                    measurements=measurements,
                    seed=seed,
                    scenario_id=scenario_id,
                    round_number=round_number,
                )
            ]

        for dimension in selected_dimensions:

            intervention_cost = costs[dimension]

            if intervention_cost > remaining_budget:
                continue

            remaining_budget -= intervention_cost
            total_cost += intervention_cost
            attempts += 1

            attempt_number = dimension_attempts[dimension]
            dimension_attempts[dimension] += 1

            success = intervention_succeeds(
                seed=seed,
                scenario_id=scenario_id,
                dimension=dimension,
                attempt_number=attempt_number,
                probability=probabilities[dimension],
            )

            if success:
                apply_intervention(measurements, dimension)
                successful_interventions += 1

        if is_adequate(measurements):
            break

        if remaining_budget <= 0:
            break

    successful = is_adequate(measurements)

    return {
        "initially_inadequate": True,
        "successful": successful,
        "cost": total_cost,
        "attempts": attempts,
        "successful_interventions": successful_interventions,
        "budget_exhausted": (
            not successful and remaining_budget <= 0
        ),
    }


# ---------------------------------------------------------
# EVALUATE ONE CONFIGURATION
# ---------------------------------------------------------

def evaluate_configuration(
    scenarios: list[dict],
    strategy: str,
    seed: int,
    budget: float,
    cost_profile_name: str,
    success_profile_name: str,
) -> dict:

    costs = COST_PROFILES[cost_profile_name]
    probabilities = SUCCESS_PROFILES[success_profile_name]

    results = [
        simulate_scenario(
            scenario=scenario,
            strategy=strategy,
            seed=seed,
            budget=budget,
            costs=costs,
            probabilities=probabilities,
        )
        for scenario in scenarios
    ]

    inadequate_results = [
        result
        for result in results
        if result["initially_inadequate"]
    ]

    total_inadequate = len(inadequate_results)

    successful = sum(
        result["successful"]
        for result in inadequate_results
    )

    unsuccessful = total_inadequate - successful

    total_cost = sum(result["cost"] for result in results)

    total_attempts = sum(result["attempts"] for result in results)

    successful_interventions = sum(
        result["successful_interventions"]
        for result in results
    )

    budget_exhausted = sum(
        result["budget_exhausted"]
        for result in inadequate_results
    )

    success_rate = (
        successful / total_inadequate
        if total_inadequate
        else 0.0
    )

    average_cost = (
        total_cost / total_inadequate
        if total_inadequate
        else 0.0
    )

    return {
        "seed": seed,
        "strategy": strategy,
        "budget": budget,
        "cost_profile": cost_profile_name,
        "success_profile": success_profile_name,
        "initially_inadequate": total_inadequate,
        "successful_scenarios": successful,
        "unsuccessful_scenarios": unsuccessful,
        "success_rate": success_rate,
        "total_cost": total_cost,
        "average_cost_per_inadequate": average_cost,
        "interventions_attempted": total_attempts,
        "successful_interventions": successful_interventions,
        "budget_exhausted": budget_exhausted,
    }


# ---------------------------------------------------------
# MULTI-SEED SENSITIVITY ANALYSIS
# ---------------------------------------------------------

def run_sensitivity_analysis(scenarios: list[dict]) -> list[dict]:

    detailed_results = []

    configurations = [
        (budget, cost_name, success_name)
        for budget in BUDGETS
        for cost_name in COST_PROFILES
        for success_name in SUCCESS_PROFILES
    ]

    total_runs = (
        len(configurations)
        * len(STRATEGIES)
        * len(SEEDS)
    )

    completed_runs = 0

    print("\n======= THE UNSEEN V3 STRATEGY SENSITIVITY ANALYSIS =======")
    print(f"Evaluation scenarios: {len(scenarios)}")
    print(f"Random seeds: {SEEDS}")
    print(f"Configurations: {len(configurations)}")
    print(f"Strategies: {len(STRATEGIES)}")
    print(f"Total simulation runs: {total_runs}")

    for budget, cost_name, success_name in configurations:

        for strategy in STRATEGIES:

            for seed in SEEDS:

                result = evaluate_configuration(
                    scenarios=scenarios,
                    strategy=strategy,
                    seed=seed,
                    budget=budget,
                    cost_profile_name=cost_name,
                    success_profile_name=success_name,
                )

                detailed_results.append(result)

                completed_runs += 1

        print(
            f"Completed configuration: "
            f"budget={budget:.1f}, "
            f"cost={cost_name}, "
            f"success={success_name}"
        )

    print(f"\nCompleted {completed_runs}/{total_runs} simulation runs.")

    return detailed_results


# ---------------------------------------------------------
# AGGREGATE RESULTS ACROSS SEEDS
# ---------------------------------------------------------

def aggregate_results(detailed_results: list[dict]) -> list[dict]:

    grouped = defaultdict(list)

    for result in detailed_results:
        key = (
            result["budget"],
            result["cost_profile"],
            result["success_profile"],
            result["strategy"],
        )

        grouped[key].append(result)

    summary_results = []

    for key, runs in grouped.items():

        budget, cost_name, success_name, strategy = key

        rates = [run["success_rate"] for run in runs]
        costs = [run["total_cost"] for run in runs]
        average_costs = [
            run["average_cost_per_inadequate"]
            for run in runs
        ]

        summary_results.append({
            "budget": budget,
            "cost_profile": cost_name,
            "success_profile": success_name,
            "strategy": strategy,
            "replications": len(runs),
            "mean_success_rate": mean(rates),
            "std_success_rate": pstdev(rates),
            "mean_total_cost": mean(costs),
            "mean_cost_per_inadequate": mean(average_costs),
            "mean_interventions_attempted": mean(
                [run["interventions_attempted"] for run in runs]
            ),
            "mean_successful_interventions": mean(
                [run["successful_interventions"] for run in runs]
            ),
            "mean_budget_exhausted": mean(
                [run["budget_exhausted"] for run in runs]
            ),
        })

    return summary_results


# ---------------------------------------------------------
# SAVE RESULTS
# ---------------------------------------------------------

def save_results(
    detailed_results: list[dict],
    summary_results: list[dict],
) -> None:

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    detailed_file = OUTPUT_FILE.with_name(
        "strategy_sensitivity_detailed.csv"
    )

    summary_file = OUTPUT_FILE

    with detailed_file.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(detailed_results[0].keys()),
        )

        writer.writeheader()
        writer.writerows(detailed_results)

    with summary_file.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(summary_results[0].keys()),
        )

        writer.writeheader()
        writer.writerows(summary_results)

    print("\nResults saved:")
    print(f"Detailed results: {detailed_file}")
    print(f"Aggregated results: {summary_file}")


# ---------------------------------------------------------
# DISPLAY COMPARISON
# ---------------------------------------------------------

def display_results(summary_results: list[dict]) -> None:

    print("\n======= AGGREGATED STRATEGY COMPARISON =======")

    print(
        f"{'Budget':<8}"
        f"{'Cost profile':<13}"
        f"{'Success profile':<17}"
        f"{'Strategy':<32}"
        f"{'Success':>10}"
        f"{'Std dev':>10}"
        f"{'Avg cost':>12}"
    )

    print("-" * 102)

    for result in summary_results:

        print(
            f"{result['budget']:<8.1f}"
            f"{result['cost_profile']:<13}"
            f"{result['success_profile']:<17}"
            f"{result['strategy']:<32}"
            f"{result['mean_success_rate'] * 100:>9.2f}%"
            f"{result['std_success_rate'] * 100:>9.2f}%"
            f"{result['mean_cost_per_inadequate']:>12.2f}"
        )


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------

def main() -> None:

    scenarios = load_scenarios()

    detailed_results = run_sensitivity_analysis(scenarios)

    summary_results = aggregate_results(detailed_results)

    display_results(summary_results)

    save_results(detailed_results, summary_results)

    print("\nSensitivity analysis completed.")
    print(
        "Reminder: intervention costs and success probabilities "
        "are illustrative assumptions, not measured telescope costs "
        "or empirical astronomy success rates."
    )


if __name__ == "__main__":
    main()