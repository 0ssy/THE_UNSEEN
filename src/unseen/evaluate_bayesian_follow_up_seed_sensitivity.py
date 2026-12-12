"""Measure Bayesian follow-up policy sensitivity across new IB1.0 draws.

The experiment regenerates IB1.0 independently for each dataset seed, preserving
its seven scenario families and family-held-out test split. It therefore measures
within-generator dataset-seed sensitivity, not new-family or astronomical
generalisation.
"""

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

from unseen.evaluate_bayesian_follow_up_ib1 import DEFAULT_BUDGET, DEFAULT_DRAWS, evaluate
from unseen.generate_independent_benchmark import generate


DEFAULT_DATASET_SEEDS = (20261215, 20261216, 20261217, 20261218, 20261219)
METRICS = (
    "accuracy",
    "balanced_accuracy",
    "brier_score",
    "log_loss",
    "mean_posterior_probability",
    "mean_posterior_entropy_nats",
)
STRATEGIES = (
    "no_followup",
    "random",
    "largest_quality_gap",
    "legacy_recommender",
    "expected_information_gain",
)


def _summary(values):
    return {
        "mean": float(statistics.fmean(values)),
        "population_sd": float(statistics.pstdev(values)),
        "minimum": float(min(values)),
        "maximum": float(max(values)),
    }


def evaluate_seed_sensitivity(
    output_path=None,
    *,
    dataset_seeds=DEFAULT_DATASET_SEEDS,
    per_family=250,
    policy_seed=20261220,
    budget=DEFAULT_BUDGET,
    draws=DEFAULT_DRAWS,
):
    dataset_seeds = tuple(dataset_seeds)
    if len(dataset_seeds) < 2:
        raise ValueError("At least two dataset seeds are required.")
    if len(set(dataset_seeds)) != len(dataset_seeds):
        raise ValueError("Dataset seeds must be unique.")
    if any(isinstance(seed, bool) or not isinstance(seed, int) for seed in dataset_seeds):
        raise ValueError("Dataset seeds must be integers.")
    if per_family < 1:
        raise ValueError("per_family must be positive.")
    if budget < 0 or not math.isfinite(float(budget)):
        raise ValueError("budget must be finite and non-negative.")
    if draws < 8:
        raise ValueError("draws must be at least 8.")

    seed_results = []
    with tempfile.TemporaryDirectory(prefix="unseen-bayes-seeds-") as temporary:
        root = Path(temporary)
        for index, dataset_seed in enumerate(dataset_seeds):
            dataset_dir = root / f"ib1-seed-{dataset_seed}"
            generate(dataset_dir, per_family=per_family, seed=dataset_seed)
            result = evaluate(
                dataset_dir,
                split="test",
                seed=policy_seed + index,
                budget=budget,
                draws=draws,
            )
            seed_results.append({
                "dataset_seed": dataset_seed,
                "policy_seed": policy_seed + index,
                "evaluation_count": result["evaluation_count"],
                "physical_signal_prevalence": result["physical_signal_prevalence_in_evaluated_cases"],
                "initial_posterior_metrics": result["initial_posterior_metrics"],
                "strategies": result["strategies"],
                "decision_boundary": result["decision_boundary"],
                "input_file_sha256": result["input_file_sha256"],
            })

    aggregate = {}
    for strategy in STRATEGIES:
        aggregate[strategy] = {
            metric: _summary([
                float(item["strategies"][strategy]["metrics"][metric])
                for item in seed_results
            ])
            for metric in METRICS
        }
        aggregate[strategy]["mean_simulated_cost_units"] = _summary([
            float(item["strategies"][strategy]["mean_simulated_cost_units"])
            for item in seed_results
        ])
        aggregate[strategy]["mean_model_expected_information_gain_nats"] = _summary([
            float(item["strategies"][strategy]["mean_model_expected_information_gain_nats"])
            for item in seed_results
        ])
        aggregate[strategy]["mean_realized_entropy_reduction_nats"] = _summary([
            float(item["strategies"][strategy]["mean_realized_entropy_reduction_nats"])
            for item in seed_results
        ])

    eig_brier = [
        float(item["strategies"]["expected_information_gain"]["metrics"]["brier_score"])
        for item in seed_results
    ]
    random_brier = [
        float(item["strategies"]["random"]["metrics"]["brier_score"])
        for item in seed_results
    ]
    paired_brier_improvement = [
        random_value - eig_value
        for random_value, eig_value in zip(random_brier, eig_brier)
    ]

    result = {
        "experiment": "IB1.0 Bayesian follow-up dataset-seed sensitivity",
        "dataset_version": "IB1.0",
        "partition": "test",
        "scenario_family_scope": "Same seven IB1.0 scenario families and same two held-out test families; new independent random draws for each dataset seed.",
        "dataset_seeds": list(dataset_seeds),
        "policy_seed_base": int(policy_seed),
        "per_family": int(per_family),
        "test_cases_per_dataset": int(2 * per_family),
        "monte_carlo_draws": int(draws),
        "budget_cost_units": float(budget),
        "seed_results": seed_results,
        "aggregate": aggregate,
        "expected_information_gain_vs_random": {
            "paired_brier_improvement_definition": "Random-policy Brier score minus expected-information-gain-policy Brier score; positive values favour expected information gain.",
            "paired_brier_improvement_by_dataset_seed": paired_brier_improvement,
            "paired_brier_improvement_summary": _summary(paired_brier_improvement),
            "seeds_where_eig_brier_lower_than_random": int(sum(value > 0 for value in paired_brier_improvement)),
            "seed_count": len(dataset_seeds),
        },
        "decision_boundary": {
            "ground_truth_passed_to_action_policy": False,
            "initial_posteriors_and_first_actions_frozen_before_hidden_labels_opened": True,
            "hidden_truth_used_only_by_followup_measurement_simulator_and_final_scoring": True,
            "hidden_physical_depth_not_used_by_followup_simulator": True,
            "followup_signal_parameters_sampled_from_current_model_posterior": True,
        },
        "interpretation": (
            "This is descriptive sensitivity to new random draws within the same IB1.0 generator "
            "and seven scenario families. The seed-level standard deviations are not confidence "
            "intervals and do not establish superiority. The follow-up simulator and policy share "
            "a simplified likelihood family; no real astronomical or mission generalisation is tested."
        ),
    }
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
    return result


def main():
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Evaluate Bayesian follow-up sensitivity across independent IB1.0 dataset seeds."
    )
    parser.add_argument("--dataset-seeds", nargs="+", type=int, default=list(DEFAULT_DATASET_SEEDS))
    parser.add_argument("--per-family", type=int, default=250)
    parser.add_argument("--policy-seed", type=int, default=20261220)
    parser.add_argument("--budget", type=float, default=DEFAULT_BUDGET)
    parser.add_argument("--draws", type=int, default=DEFAULT_DRAWS)
    parser.add_argument(
        "--output",
        default=str(project_root / "results" / "independent_benchmark" / "ib1_bayesian_follow_up_seed_sensitivity.json"),
    )
    args = parser.parse_args()
    result = evaluate_seed_sensitivity(
        args.output,
        dataset_seeds=args.dataset_seeds,
        per_family=args.per_family,
        policy_seed=args.policy_seed,
        budget=args.budget,
        draws=args.draws,
    )
    print(json.dumps({
        "experiment": result["experiment"],
        "dataset_seeds": result["dataset_seeds"],
        "per_family": result["per_family"],
        "aggregate": result["aggregate"],
        "expected_information_gain_vs_random": result["expected_information_gain_vs_random"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
