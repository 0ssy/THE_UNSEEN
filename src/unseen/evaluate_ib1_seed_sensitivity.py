"""Evaluate IB1 performance stability across independent random draws.

Scenario-family definitions and their train/validation/test assignment remain
fixed. Each seed creates new cases within those same families. This measures
seed sensitivity within the existing simulator design; it is not validation
on new scenario families or astronomical observations.
"""

import argparse
import json
import statistics
import tempfile
from pathlib import Path

from unseen.evaluate_independent_baselines import evaluate as evaluate_baselines
from unseen.evaluate_independent_benchmark import evaluate as evaluate_uere
from unseen.generate_independent_benchmark import generate


DEFAULT_SEEDS = (20261206, 20261207, 20261208, 20261209, 20261210)
MODEL_SEED = 20261208
METHODS = {
    "uere": ("accuracy", "balanced_accuracy", "macro_f1"),
    "majority_class": ("accuracy", "balanced_accuracy", "macro_f1"),
    "transparent_rule": ("accuracy", "balanced_accuracy", "macro_f1"),
    "random_forest": ("accuracy", "balanced_accuracy", "macro_f1"),
}


def _extract_metrics(uere_result, baseline_result):
    metrics = {
        "uere": uere_result["metrics"],
        "majority_class": baseline_result["baselines"]["majority_class"],
        "transparent_rule": baseline_result["baselines"]["transparent_rule"]["metrics"],
        "random_forest": baseline_result["baselines"]["random_forest"]["metrics"],
    }
    return {
        method: {name: float(values[name]) for name in names}
        for method, names in METHODS.items()
        for values in [metrics[method]]
    }


def _summarise(runs):
    summary = {}
    for method, metric_names in METHODS.items():
        summary[method] = {}
        for metric in metric_names:
            values = [run["metrics"][method][metric] for run in runs]
            summary[method][metric] = {
                "mean": float(statistics.mean(values)),
                "population_standard_deviation": float(statistics.pstdev(values)),
                "minimum": float(min(values)),
                "maximum": float(max(values)),
                "values_by_seed": [
                    {"seed": run["dataset_seed"], "value": run["metrics"][method][metric]}
                    for run in runs
                ],
            }
    return summary


def evaluate_seed_sensitivity(
    *,
    profile_path,
    seeds=DEFAULT_SEEDS,
    per_family=250,
    output_path=None,
):
    seeds = tuple(int(seed) for seed in seeds)
    if len(seeds) < 2:
        raise ValueError("At least two distinct dataset seeds are required.")
    if len(seeds) != len(set(seeds)):
        raise ValueError("Dataset seeds must be unique.")
    if per_family < 1:
        raise ValueError("per_family must be positive.")

    runs = []
    with tempfile.TemporaryDirectory(prefix="unseen-ib1-seed-sensitivity-") as temporary:
        root = Path(temporary)
        for seed in seeds:
            dataset_dir = root / f"seed-{seed}"
            manifest = generate(dataset_dir, per_family=per_family, seed=seed)
            uere_result = evaluate_uere(
                dataset_dir,
                split="test",
                profile_path=profile_path,
                output_path=None,
            )
            baseline_result = evaluate_baselines(
                dataset_dir,
                profile_path=profile_path,
                output_path=None,
                seed=MODEL_SEED,
            )
            runs.append({
                "dataset_seed": seed,
                "per_family": per_family,
                "record_count": manifest["record_count"],
                "test_count": uere_result["assessment_count"],
                "held_out_scenario_families": manifest["scenario_families_by_partition"]["test"],
                "metrics": _extract_metrics(uere_result, baseline_result),
                "leakage_checks": {
                    "uere_ground_truth_passed_to_reasoning_engine": uere_result["ground_truth_passed_to_reasoning_engine"],
                    "baseline_test_labels_indexed_after_predictions": baseline_result["test_labels_indexed_after_predictions"],
                    "scenario_family_disjointness_verified": manifest["family_partition_is_disjoint"],
                },
            })

    output = {
        "analysis": "IB1 multi-seed robustness within fixed scenario-family definitions",
        "dataset_version": "IB1.0",
        "dataset_seeds": list(seeds),
        "random_forest_model_seed": MODEL_SEED,
        "per_family": per_family,
        "test_cases_per_seed": runs[0]["test_count"],
        "same_scenario_family_partition_across_seeds": True,
        "methods": list(METHODS),
        "runs": runs,
        "summary": _summarise(runs),
        "interpretation": (
            "This experiment measures variability across newly generated random cases "
            "within the same seven IB1 scenario-family definitions and fixed family split. "
            "It does not test generalisation to unseen families, new physical models, "
            "real mission data, or astronomical populations. The fixed IB1 profile is "
            "not tuned during this experiment."
        ),
    }
    if output_path:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Measure IB1 score variability across independent dataset seeds.")
    parser.add_argument("--profile", default=str(root / "configs" / "independent_benchmark_uere_profile.json"))
    parser.add_argument("--seeds", type=int, nargs="+", default=list(DEFAULT_SEEDS))
    parser.add_argument("--per-family", type=int, default=250)
    parser.add_argument("--output", default=str(root / "results" / "independent_benchmark" / "ib1_seed_sensitivity.json"))
    args = parser.parse_args()
    result = evaluate_seed_sensitivity(
        profile_path=args.profile,
        seeds=args.seeds,
        per_family=args.per_family,
        output_path=args.output,
    )
    print(json.dumps({
        "dataset_seeds": result["dataset_seeds"],
        "test_cases_per_seed": result["test_cases_per_seed"],
        "uere_accuracy_mean": result["summary"]["uere"]["accuracy"]["mean"],
        "uere_accuracy_sd": result["summary"]["uere"]["accuracy"]["population_standard_deviation"],
        "summary": result["summary"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
