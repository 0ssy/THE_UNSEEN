"""Evaluate the legacy follow-up heuristic on the held-out IB1 split.

Recommendations use public evidence only. Hidden labels are joined after all
initial recommendations are fixed. The follow-up response model is deterministic
and evaluates observation-quality thresholds, not detection or information gain.
"""

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from unseen.evaluate_independent_benchmark import audit_public_evidence
from unseen.generalise_evidence import GeneralisedUERE
from unseen.next_observation import recommend_next_observation


ACTION_DIMENSIONS = ("coverage", "sensitivity", "noise", "event_coverage")
LEGACY_THRESHOLDS = {
    "coverage": 0.65,
    "sensitivity": 0.55,
    "noise": 0.25,
    "event_coverage": 0.55,
}
IMPROVED_VALUES = {
    "coverage": 0.80,
    "sensitivity": 0.75,
    "noise": 0.15,
    "event_coverage": 0.75,
}
DEFAULT_SEED = 20261208
MAX_BUDGET = 4


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _case_from_record(record):
    observation = record.get("observation") or {}
    signal = record.get("signal") or {}
    return {
        "scenario_id": record["investigation_id"],
        "observed_fraction": float(observation.get("observed_fraction") or 0.0),
        "relative_sensitivity": float(observation.get("relative_sensitivity") or 0.0),
        "noise_level": float(observation.get("noise_level") or 0.0),
        "event_coverage": float(observation.get("event_coverage") or 0.0),
        "snr_proxy": float(signal.get("detection_statistic") or 0.0),
        "usable_observations": int(observation.get("usable_observations") or 0),
    }


def _quality_gaps(case, quality_rule):
    return {
        "coverage": max(0.0, (quality_rule["observed_fraction_min"] - case["observed_fraction"]) / quality_rule["observed_fraction_min"]),
        "sensitivity": max(0.0, (quality_rule["relative_sensitivity_min"] - case["relative_sensitivity"]) / quality_rule["relative_sensitivity_min"]),
        "noise": max(0.0, (case["noise_level"] - quality_rule["noise_level_max"]) / quality_rule["noise_level_max"]),
        "event_coverage": max(0.0, (quality_rule["event_coverage_min"] - case["event_coverage"]) / quality_rule["event_coverage_min"]),
    }


def _quality_deficiencies(case, quality_rule):
    gaps = _quality_gaps(case, quality_rule)
    deficient = {dimension for dimension, gap in gaps.items() if gap > 0}
    if case["usable_observations"] < quality_rule["usable_observations_min"]:
        deficient.add("usable_observations")
    return deficient


def _is_adequate(case, quality_rule):
    return not _quality_deficiencies(case, quality_rule)


def _apply_action(case, dimension):
    updated = dict(case)
    if dimension == "coverage":
        updated["observed_fraction"] = max(updated["observed_fraction"], IMPROVED_VALUES[dimension])
    elif dimension == "sensitivity":
        updated["relative_sensitivity"] = max(updated["relative_sensitivity"], IMPROVED_VALUES[dimension])
    elif dimension == "noise":
        updated["noise_level"] = min(updated["noise_level"], IMPROVED_VALUES[dimension])
    elif dimension == "event_coverage":
        updated["event_coverage"] = max(updated["event_coverage"], IMPROVED_VALUES[dimension])
    else:
        raise ValueError(f"Unsupported simulated action: {dimension}")
    # A new follow-up is assumed to yield usable samples. The model does not
    # simulate how many samples arrive or whether the detector changes outcome.
    updated["usable_observations"] = max(1, updated["usable_observations"])
    return updated


def _run_budget_trajectories(case, quality_rule, seed):
    initial = dict(case)
    trajectories = {strategy: [dict(initial)] for strategy in ("recommender", "random", "largest_quality_gap")}
    randomizer = random.Random(seed)
    for _step in range(MAX_BUDGET):
        for strategy in trajectories:
            current = trajectories[strategy][-1]
            deficient = _quality_deficiencies(current, quality_rule)
            actionable = [name for name in ACTION_DIMENSIONS if name in deficient]
            if not actionable:
                trajectories[strategy].append(dict(current))
                continue
            if strategy == "recommender":
                recommendation = recommend_next_observation(current)
                selected = recommendation["recommended_dimension"]
                if selected not in ACTION_DIMENSIONS:
                    trajectories[strategy].append(dict(current))
                    continue
            elif strategy == "random":
                # Controlled random baseline samples an actual IB1 deficient dimension.
                selected = randomizer.choice(actionable)
            else:
                gaps = _quality_gaps(current, quality_rule)
                selected = max(actionable, key=lambda name: gaps[name])
            trajectories[strategy].append(_apply_action(current, selected))
    return trajectories


def evaluate(dataset_dir, *, output_path=None, seed=DEFAULT_SEED, split="test"):
    dataset_dir = Path(dataset_dir)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    partition_doc = json.loads((dataset_dir / manifest["partition_index_file"]).read_text(encoding="utf-8"))
    evidence_doc = json.loads((dataset_dir / manifest["public_evidence_file"]).read_text(encoding="utf-8"))
    for filename in (manifest["public_evidence_file"], manifest["partition_index_file"]):
        if _sha256(dataset_dir / filename) != manifest["files_sha256"][filename]:
            raise ValueError(f"SHA-256 mismatch for {filename}.")
    if manifest.get("dataset_version") != partition_doc.get("dataset_version"):
        raise ValueError("Manifest and partition dataset versions do not match.")
    if split not in partition_doc.get("partitions", {}):
        raise ValueError(f"Unknown partition {split!r}.")

    family_names = set().union(*map(set, manifest["scenario_families_by_partition"].values()))
    records = audit_public_evidence(evidence_doc, GeneralisedUERE(), family_names)
    by_id = {record["investigation_id"]: record for record in records}
    selected_ids = partition_doc["partitions"][split]
    if len(set(selected_ids)) != len(selected_ids) or not set(selected_ids).issubset(by_id):
        raise ValueError("Partition IDs must be unique and present in public evidence.")
    selected_records = [by_id[identifier] for identifier in selected_ids]

    # Generate and freeze every recommendation before opening hidden labels.
    cases = {record["investigation_id"]: _case_from_record(record) for record in selected_records}
    recommendations = {
        identifier: recommend_next_observation(case)
        for identifier, case in cases.items()
    }

    labels_path = dataset_dir / manifest["hidden_labels_file"]
    if _sha256(labels_path) != manifest["files_sha256"][manifest["hidden_labels_file"]]:
        raise ValueError("SHA-256 mismatch for hidden labels.")
    labels_doc = json.loads(labels_path.read_text(encoding="utf-8"))
    if labels_doc.get("dataset_version") != manifest["dataset_version"]:
        raise ValueError("Hidden labels dataset version does not match manifest.")
    truth = labels_doc.get("truth", {})
    quality_rule = manifest["independent_quality_rule"]
    if not set(selected_ids).issubset(truth):
        raise ValueError("Hidden truth is incomplete for the selected partition.")
    for identifier in selected_ids:
        stored_adequacy = truth[identifier]["observation_quality_adequate_under_ib1_rule"]
        if bool(stored_adequacy) != _is_adequate(cases[identifier], quality_rule):
            raise ValueError(f"IB1 quality-rule mismatch for {identifier}.")

    initially_inadequate = []
    initially_adequate = []
    primary_hits = 0
    primary_misses = 0
    unnecessary_quality_actions = 0
    recommendation_counts = Counter()
    by_family = defaultdict(lambda: {"count": 0, "primary_hit_count": 0, "inadequate_count": 0})
    for identifier in selected_ids:
        case = cases[identifier]
        rec = recommendations[identifier]
        deficiencies = _quality_deficiencies(case, quality_rule)
        adequate = not deficiencies
        family = truth[identifier]["scenario_family"]
        by_family[family]["count"] += 1
        if adequate:
            initially_adequate.append(identifier)
            if rec["recommended_dimension"] in ACTION_DIMENSIONS:
                unnecessary_quality_actions += 1
        else:
            initially_inadequate.append(identifier)
            by_family[family]["inadequate_count"] += 1
            if rec["recommended_dimension"] in deficiencies:
                primary_hits += 1
                by_family[family]["primary_hit_count"] += 1
            else:
                primary_misses += 1
        recommendation_counts[rec["recommended_dimension"]] += 1

    trajectories = {}
    for index, identifier in enumerate(selected_ids):
        # Per-record seeds keep the random sequence deterministic and isolate
        # case order from future additions to the benchmark.
        case_seed = int(seed) + index * 7919
        trajectories[identifier] = _run_budget_trajectories(cases[identifier], quality_rule, case_seed)

    budget_results = {}
    denominator = len(initially_inadequate)
    for budget in range(MAX_BUDGET + 1):
        strategy_results = {}
        for strategy in ("recommender", "random", "largest_quality_gap"):
            successful = 0
            action_count = 0
            for identifier in initially_inadequate:
                path = trajectories[identifier][strategy]
                state = path[budget]
                successful += int(_is_adequate(state, quality_rule))
                action_count += sum(
                    path[step] != path[step - 1]
                    for step in range(1, budget + 1)
                )
            strategy_results[strategy] = {
                "resolved_quality_deficiency_count": successful,
                "resolution_rate_among_initially_inadequate": successful / denominator if denominator else None,
                "mean_simulated_action_units_per_initially_inadequate_case": action_count / denominator if denominator else None,
                "simulated_action_units": action_count,
            }
        budget_results[str(budget)] = strategy_results

    result = {
        "dataset_version": manifest["dataset_version"],
        "partition": split,
        "held_out_scenario_families": manifest["scenario_families_by_partition"][split],
        "evaluation_count": len(selected_ids),
        "quality_rule": quality_rule,
        "legacy_recommender_thresholds": LEGACY_THRESHOLDS,
        "primary_recommendation_correctness": {
            "definition": "Among IB1-quality-inadequate cases, a hit means the recommender's primary dimension is deficient under the fixed IB1 quality rule. The hidden outcome label is not a recommendation input.",
            "initially_inadequate_count": len(initially_inadequate),
            "primary_hit_count": primary_hits,
            "primary_miss_count": primary_misses,
            "primary_hit_rate": primary_hits / len(initially_inadequate) if initially_inadequate else None,
            "initially_adequate_count": len(initially_adequate),
            "unnecessary_quality_action_count_on_initially_adequate_cases": unnecessary_quality_actions,
            "recommendation_dimension_counts": dict(recommendation_counts),
            "by_held_out_family": dict(by_family),
        },
        "deterministic_quality_follow_up_budget_sweep": {
            "budgets_in_single_dimension_actions": list(range(MAX_BUDGET + 1)),
            "simulated_response": "Each action raises the selected quality metric to the fixed IMPROVED_VALUES in this module and assumes at least one usable sample. No new detector statistic or outcome label is simulated.",
            "unit_action_cost": 1,
            "budget_results": budget_results,
            "strategies": {
                "recommender": "Recompute the existing rule after each simulated improvement.",
                "random": "Choose uniformly among currently deficient IB1 dimensions using a recorded seed.",
                "largest_quality_gap": "Choose the largest normalized remaining gap under the IB1 oracle quality rule; this is a simple transparent comparator using public measurements, not a learned model.",
            },
        },
        "information_gain": {
            "status": "not_estimable",
            "reason": "IB1 does not model new photometric measurements, detector outcomes, posterior updates, or information content after follow-up. The deterministic quality changes are not information gain.",
        },
        "cost_interpretation": "Action units and budgets are simulator bookkeeping only. They are not telescope time, money, or observing-cost estimates.",
        "ground_truth_or_labels_passed_to_recommender": False,
        "recommendations_generated_before_hidden_labels_opened": True,
        "input_file_sha256": {
            manifest["public_evidence_file"]: manifest["files_sha256"][manifest["public_evidence_file"]],
            manifest["partition_index_file"]: manifest["files_sha256"][manifest["partition_index_file"]],
            manifest["hidden_labels_file"]: manifest["files_sha256"][manifest["hidden_labels_file"]],
        },
        "random_seed": int(seed),
        "interpretation": "This evaluates agreement with a fixed synthetic observation-quality rule and a deterministic response assumption. It does not validate scientific follow-up decisions, information gain, or real observatory scheduling.",
    }
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main():
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Evaluate follow-up recommendations on the held-out IB1 partition.")
    parser.add_argument("--dataset-dir", default=str(project_root / "data" / "benchmark" / "independent_v1"))
    parser.add_argument("--split", choices=("train", "validation", "test"), default="test")
    parser.add_argument("--output", default=str(project_root / "results" / "independent_benchmark" / "ib1_follow_up_evaluation.json"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    result = evaluate(args.dataset_dir, split=args.split, output_path=args.output, seed=args.seed)
    summary = result["primary_recommendation_correctness"]
    print(json.dumps({
        "dataset_version": result["dataset_version"],
        "partition": result["partition"],
        "evaluation_count": result["evaluation_count"],
        "primary_hit_rate": summary["primary_hit_rate"],
        "information_gain_status": result["information_gain"]["status"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
