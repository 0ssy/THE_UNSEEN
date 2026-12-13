"""Stress-test Bayesian follow-up policies under follow-up outcome-model mismatch."""

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

from unseen.evaluate_bayesian_follow_up_ib1 import (
    DEFAULT_BUDGET,
    DEFAULT_DRAWS,
    evaluate,
)
from unseen.generate_independent_benchmark import generate


DEFAULT_DATASET_SEEDS = (20261215, 20261216, 20261217, 20261218, 20261219)
STRATEGIES = (
    "no_followup",
    "random",
    "largest_quality_gap",
    "legacy_recommender",
    "expected_information_gain",
)
METRICS = (
    "accuracy_at_0_5",
    "brier_score",
    "log_loss",
    "mean_posterior_probability",
    "mean_posterior_entropy_nats",
)
SCENARIOS = {
    "matched": {
        "outcome_noise_scale": 1.0,
        "outcome_signal_scale": 1.0,
        "outcome_noise_distribution": "normal",
        "outcome_student_t_df": 3.0,
    },
    "higher_noise": {
        "outcome_noise_scale": 1.5,
        "outcome_signal_scale": 1.0,
        "outcome_noise_distribution": "normal",
        "outcome_student_t_df": 3.0,
    },
    "weaker_signal": {
        "outcome_noise_scale": 1.0,
        "outcome_signal_scale": 0.7,
        "outcome_noise_distribution": "normal",
        "outcome_student_t_df": 3.0,
    },
    "heavy_tailed_noise": {
        "outcome_noise_scale": 1.0,
        "outcome_signal_scale": 1.0,
        "outcome_noise_distribution": "student_t",
        "outcome_student_t_df": 3.0,
    },
    "combined_mismatch": {
        "outcome_noise_scale": 1.5,
        "outcome_signal_scale": 0.7,
        "outcome_noise_distribution": "student_t",
        "outcome_student_t_df": 3.0,
    },
}


def _summary(values):
    return {
        "mean": float(statistics.fmean(values)),
        "population_sd": float(statistics.pstdev(values)),
        "minimum": float(min(values)),
        "maximum": float(max(values)),
    }


def _strategy_snapshot(report):
    return {
        "metrics": report["metrics"],
        "mean_simulated_cost_units": report["mean_simulated_cost_units"],
        "mean_model_expected_information_gain_nats": report[
            "mean_model_expected_information_gain_nats"
        ],
        "mean_realized_entropy_reduction_nats": report[
            "mean_realized_entropy_reduction_nats"
        ],
        "case_count": report["case_count"],
    }


def evaluate_model_misspecification(
    output_path=None,
    *,
    dataset_seeds=DEFAULT_DATASET_SEEDS,
    per_family=250,
    policy_seed=20261230,
    budget=DEFAULT_BUDGET,
    draws=DEFAULT_DRAWS,
    scenario_names=tuple(SCENARIOS),
):
    dataset_seeds = tuple(dataset_seeds)
    scenario_names = tuple(scenario_names)
    if len(dataset_seeds) < 2:
        raise ValueError("At least two dataset seeds are required.")
    if len(set(dataset_seeds)) != len(dataset_seeds):
        raise ValueError("Dataset seeds must be unique.")
    if any(isinstance(seed, bool) or not isinstance(seed, int) for seed in dataset_seeds):
        raise ValueError("Dataset seeds must be integers.")
    if per_family < 1:
        raise ValueError("per_family must be positive.")
    if not math.isfinite(float(budget)) or budget < 0:
        raise ValueError("budget must be finite and non-negative.")
    if draws < 8:
        raise ValueError("draws must be at least 8.")
    if not scenario_names or len(set(scenario_names)) != len(scenario_names):
        raise ValueError("At least one unique scenario name is required.")
    unknown = sorted(set(scenario_names) - set(SCENARIOS))
    if unknown:
        raise ValueError("Unknown outcome-model scenarios: " + ", ".join(unknown))

    seed_results = []
    with tempfile.TemporaryDirectory(prefix="unseen-bayes-mismatch-") as temporary:
        root = Path(temporary)
        for index, dataset_seed in enumerate(dataset_seeds):
            dataset_dir = root / f"ib1-seed-{dataset_seed}"
            generate(dataset_dir, per_family=per_family, seed=dataset_seed)
            scenario_results = {}
            for scenario_name in scenario_names:
                outcome_model = SCENARIOS[scenario_name]
                result = evaluate(
                    dataset_dir,
                    split="test",
                    seed=policy_seed + index,
                    budget=budget,
                    draws=draws,
                    **outcome_model,
                )
                scenario_results[scenario_name] = {
                    "followup_outcome_model": result["followup_outcome_model"],
                    "initial_posterior_metrics": result["initial_posterior_metrics"],
                    "strategies": {
                        name: _strategy_snapshot(report)
                        for name, report in result["strategies"].items()
                    },
                    "decision_boundary": result["decision_boundary"],
                    "input_file_sha256": result["input_file_sha256"],
                }
            seed_results.append({
                "dataset_seed": dataset_seed,
                "policy_seed": policy_seed + index,
                "evaluation_count": result["evaluation_count"],
                "physical_signal_prevalence": result[
                    "physical_signal_prevalence_in_evaluated_cases"
                ],
                "scenario_results": scenario_results,
            })

    aggregate = {}
    paired_policy_comparisons = {}
    matched_vs_mismatch = {}
    for scenario_name in scenario_names:
        aggregate[scenario_name] = {}
        for strategy in STRATEGIES:
            reports = [
                item["scenario_results"][scenario_name]["strategies"][strategy]
                for item in seed_results
            ]
            aggregate[scenario_name][strategy] = {
                metric: _summary([
                    float(report["metrics"][metric]) for report in reports
                ])
                for metric in METRICS
            }
            for metric in (
                "mean_simulated_cost_units",
                "mean_model_expected_information_gain_nats",
                "mean_realized_entropy_reduction_nats",
            ):
                aggregate[scenario_name][strategy][metric] = _summary([
                    float(report[metric]) for report in reports
                ])

        eig_brier = [
            float(item["scenario_results"][scenario_name]["strategies"][
                "expected_information_gain"
            ]["metrics"]["brier_score"])
            for item in seed_results
        ]
        random_brier = [
            float(item["scenario_results"][scenario_name]["strategies"][
                "random"
            ]["metrics"]["brier_score"])
            for item in seed_results
        ]
        eig_log_loss = [
            float(item["scenario_results"][scenario_name]["strategies"][
                "expected_information_gain"
            ]["metrics"]["log_loss"])
            for item in seed_results
        ]
        random_log_loss = [
            float(item["scenario_results"][scenario_name]["strategies"][
                "random"
            ]["metrics"]["log_loss"])
            for item in seed_results
        ]
        eig_accuracy = [
            float(item["scenario_results"][scenario_name]["strategies"][
                "expected_information_gain"
            ]["metrics"]["accuracy_at_0_5"])
            for item in seed_results
        ]
        random_accuracy = [
            float(item["scenario_results"][scenario_name]["strategies"][
                "random"
            ]["metrics"]["accuracy_at_0_5"])
            for item in seed_results
        ]
        paired_policy_comparisons[scenario_name] = {
            "brier_improvement_random_minus_eig": _summary([
                random_value - eig_value
                for random_value, eig_value in zip(random_brier, eig_brier)
            ]),
            "log_loss_improvement_random_minus_eig": _summary([
                random_value - eig_value
                for random_value, eig_value in zip(random_log_loss, eig_log_loss)
            ]),
            "accuracy_improvement_eig_minus_random": _summary([
                eig_value - random_value
                for random_value, eig_value in zip(random_accuracy, eig_accuracy)
            ]),
            "seeds_where_eig_brier_lower_than_random": int(sum(
                eig_value < random_value
                for eig_value, random_value in zip(eig_brier, random_brier)
            )),
            "seed_count": len(dataset_seeds),
        }

    if "matched" in scenario_names:
        matched_brier = {
            item["dataset_seed"]: float(item["scenario_results"]["matched"][
                "strategies"
            ]["expected_information_gain"]["metrics"]["brier_score"])
            for item in seed_results
        }
        for scenario_name in scenario_names:
            if scenario_name == "matched":
                continue
            differences = [
                float(item["scenario_results"][scenario_name]["strategies"][
                    "expected_information_gain"
                ]["metrics"]["brier_score"]) - matched_brier[item["dataset_seed"]]
                for item in seed_results
            ]
            matched_vs_mismatch[scenario_name] = {
                "eig_brier_change_vs_matched": _summary(differences),
                "positive_means_higher_brier_worse_score": True,
            }

    result = {
        "experiment": "IB1.0 Bayesian follow-up outcome-model misspecification stress test",
        "dataset_version": "IB1.0",
        "partition": "test",
        "scenario_family_scope": (
            "Same seven IB1.0 scenario families and same two held-out test families; "
            "new independent random draws for each dataset seed."
        ),
        "dataset_seeds": list(dataset_seeds),
        "policy_seed_base": int(policy_seed),
        "per_family": int(per_family),
        "test_cases_per_dataset": int(2 * per_family),
        "monte_carlo_draws": int(draws),
        "budget_cost_units": float(budget),
        "scenario_definitions": {
            name: {
                **SCENARIOS[name],
                "policy_likelihood_remains": "Normal noise sigma=1.35 and signal scale=1.0",
            }
            for name in scenario_names
        },
        "seed_results": seed_results,
        "aggregate": aggregate,
        "paired_policy_comparisons": paired_policy_comparisons,
        "matched_vs_mismatch": matched_vs_mismatch,
        "decision_boundary": {
            "ground_truth_passed_to_action_policy": False,
            "initial_posteriors_and_first_actions_frozen_before_hidden_labels_opened": True,
            "hidden_truth_used_only_by_followup_measurement_simulator_and_final_scoring": True,
            "hidden_physical_depth_not_used_by_followup_simulator": True,
            "followup_signal_parameters_sampled_from_current_model_posterior": True,
            "policy_likelihood_unchanged_across_outcome_scenarios": True,
        },
        "interpretation": (
            "This is a synthetic stress test of follow-up outcome-model misspecification. "
            "The policy continues to compute expected information gain and update posteriors "
            "under its declared Gaussian likelihood while the follow-up outcome generator may "
            "use higher noise, weaker signals or heavy-tailed noise. Seed-level standard "
            "deviations are descriptive, not confidence intervals. Results cover new draws "
            "within the same seven IB1.0 scenario families only; they do not establish new-family "
            "generalisation or real astronomical performance."
        ),
    }
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return result


def main():
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Stress-test Bayesian follow-up policies under outcome-model mismatch."
    )
    parser.add_argument("--dataset-seeds", nargs="+", type=int, default=list(DEFAULT_DATASET_SEEDS))
    parser.add_argument("--per-family", type=int, default=250)
    parser.add_argument("--policy-seed", type=int, default=20261230)
    parser.add_argument("--budget", type=float, default=DEFAULT_BUDGET)
    parser.add_argument("--draws", type=int, default=DEFAULT_DRAWS)
    parser.add_argument("--scenarios", nargs="+", choices=tuple(SCENARIOS), default=list(SCENARIOS))
    parser.add_argument(
        "--output",
        default=str(project_root / "results" / "independent_benchmark" / "ib1_bayesian_follow_up_model_misspecification.json"),
    )
    args = parser.parse_args()
    result = evaluate_model_misspecification(
        args.output,
        dataset_seeds=args.dataset_seeds,
        per_family=args.per_family,
        policy_seed=args.policy_seed,
        budget=args.budget,
        draws=args.draws,
        scenario_names=args.scenarios,
    )
    print(json.dumps({
        "experiment": result["experiment"],
        "dataset_seeds": result["dataset_seeds"],
        "scenario_names": list(result["scenario_definitions"]),
        "aggregate": result["aggregate"],
        "paired_policy_comparisons": result["paired_policy_comparisons"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
