"""Evaluate fixed and learned baselines on the family-held-out IB1 partition.

Training outcome labels are supervised targets for fitting the Random Forest;
they are not model features. UERE and the fixed rule receive only public
evidence. Test labels are selected for scoring only after every test prediction
has been generated.
"""

import argparse
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    log_loss,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline

from unseen.generalise_evidence import BENCHMARK_CLASSES, GeneralisedUERE


DEFAULT_SEED = 20261208
FEATURES = (
    "observed_fraction", "relative_sensitivity", "noise_level", "event_coverage",
    "largest_gap_days", "cadence_days", "usable_observations", "total_observations",
    "candidate_present", "detection_statistic", "period_days", "depth_fraction",
    "duration_hours", "independent_reference_candidate_present",
    "independent_reference_validated", "independent_reference_statistic",
)
FORBIDDEN_KEYS = {
    "physical_signal_present", "physical_signal_depth_fraction", "physical_period_days",
    "scenario_family", "quality_mode_for_audit", "label_basis", "ground_truth", "truth",
    "split", "label",
}


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _walk_and_audit_public(value, family_names):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                raise ValueError(f"Hidden field leaked into public evidence: {key}")
            _walk_and_audit_public(child, family_names)
    elif isinstance(value, list):
        for child in value:
            _walk_and_audit_public(child, family_names)
    elif isinstance(value, str):
        for family in family_names:
            if family in value:
                raise ValueError(f"Scenario-family name leaked into public evidence: {family}")


def _feature_row(record):
    observation = record.get("observation") or {}
    signal = record.get("signal") or {}
    values = []
    for feature in FEATURES:
        value = observation.get(feature)
        if feature not in observation:
            value = signal.get(feature)
        if isinstance(value, bool):
            value = float(value)
        if value is None:
            values.append(np.nan)
        else:
            values.append(float(value))
    return values


def _rule_prediction(record, profile):
    observation = record.get("observation") or {}
    signal = record.get("signal") or {}
    if int(observation.get("usable_observations") or 0) <= 0:
        return "not_observed"
    if signal.get("candidate_present") is True:
        return "signal_detected"

    adequate = (
        (observation.get("observed_fraction") is not None
         and observation["observed_fraction"] >= profile["min_observed_fraction"])
        and (observation.get("relative_sensitivity") is not None
             and observation["relative_sensitivity"] >= profile["min_relative_sensitivity"])
        and (observation.get("noise_level") is not None
             and observation["noise_level"] <= profile["max_noise_level"])
        and (observation.get("event_coverage") is not None
             and observation["event_coverage"] >= profile["min_event_coverage"])
        and int(observation.get("usable_observations") or 0) >= profile["min_usable_observations"]
    )
    # This intentionally simple comparator has no independent-reference input;
    # it cannot identify a missed signal and therefore abstains on poor data.
    if adequate:
        return "absence_supported_within_scope"
    return "inconclusive"


def _ece_summary(actual, probabilities, classes, bins=10):
    predicted_indices = np.argmax(probabilities, axis=1)
    confidences = probabilities[np.arange(len(probabilities)), predicted_indices]
    correct = np.asarray(actual) == np.asarray(classes, dtype=object)[predicted_indices]
    edges = np.linspace(0.0, 1.0, bins + 1)
    rows = []
    ece = 0.0
    for index in range(bins):
        lower, upper = edges[index], edges[index + 1]
        selected = (confidences >= lower) & ((confidences < upper) if index < bins - 1 else (confidences <= upper))
        count = int(np.count_nonzero(selected))
        if count:
            mean_confidence = float(np.mean(confidences[selected]))
            accuracy = float(np.mean(correct[selected]))
            ece += count / len(confidences) * abs(mean_confidence - accuracy)
        else:
            mean_confidence = None
            accuracy = None
        rows.append({"lower": float(lower), "upper": float(upper), "count": count,
                     "mean_confidence": mean_confidence, "accuracy": accuracy})
    return {"top_label_ece_10_equal_width_bins": float(ece), "bins": rows}


def _metrics(actual, predicted, probabilities=None):
    labels = list(BENCHMARK_CLASSES)
    report = classification_report(
        actual, predicted, labels=labels, output_dict=True, zero_division=0
    )
    result = {
        "evaluation_count": len(actual),
        "accuracy": float(accuracy_score(actual, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(actual, predicted)),
        "macro_f1": float(report["macro avg"]["f1-score"]),
        "per_class_metrics": {
            label: {
                "precision": float(report[label]["precision"]),
                "recall": float(report[label]["recall"]),
                "f1": float(report[label]["f1-score"]),
                "support": int(report[label]["support"]),
            }
            for label in labels
        },
        "confusion_matrix": {
            truth: {guess: int(value) for guess, value in zip(
                labels, row
            )}
            for truth, row in zip(labels, confusion_matrix(actual, predicted, labels=labels))
        },
    }
    covered = np.asarray(predicted) != "inconclusive"
    result["inconclusive_as_abstention"] = {
        "abstention_count": int(len(predicted) - np.count_nonzero(covered)),
        "abstention_rate": float(1.0 - np.mean(covered)),
        "coverage": float(np.mean(covered)),
        "covered_count": int(np.count_nonzero(covered)),
        "selective_accuracy": (
            float(accuracy_score(np.asarray(actual)[covered], np.asarray(predicted)[covered]))
            if np.any(covered) else None
        ),
        "definition": "An inconclusive class prediction is counted as an abstention; coverage is the fraction assigned another outcome.",
    }
    if probabilities is not None:
        one_hot = np.zeros((len(actual), len(labels)), dtype=float)
        label_to_index = {label: index for index, label in enumerate(labels)}
        for row, label in enumerate(actual):
            one_hot[row, label_to_index[label]] = 1.0
        sorted_labels = sorted(labels)
        sorted_probabilities = probabilities[:, [label_to_index[label] for label in sorted_labels]]
        confidence = np.max(probabilities, axis=1)
        predicted_array = np.asarray(predicted)
        confidence_thresholds = []
        for threshold in (0.5, 0.6, 0.7, 0.8, 0.9):
            retained = confidence >= threshold
            retained_actual = np.asarray(actual)[retained]
            retained_predicted = predicted_array[retained]
            confidence_thresholds.append({
                "threshold": threshold,
                "coverage": float(np.mean(retained)),
                "abstention_rate": float(1.0 - np.mean(retained)),
                "retained_count": int(np.count_nonzero(retained)),
                "selective_accuracy": (
                    float(accuracy_score(retained_actual, retained_predicted))
                    if len(retained_actual) else None
                ),
                "selective_balanced_accuracy": (
                    float(balanced_accuracy_score(retained_actual, retained_predicted))
                    if len(retained_actual) else None
                ),
            })
        result["probability_metrics"] = {
            "multiclass_brier_score_sum_over_classes": float(np.mean(np.sum((probabilities - one_hot) ** 2, axis=1))),
            "multiclass_log_loss": float(log_loss(actual, sorted_probabilities, labels=sorted_labels)),
            "macro_roc_auc_ovr": float(roc_auc_score(
                actual, sorted_probabilities, labels=sorted_labels, multi_class="ovr", average="macro"
            )),
            "top_label_calibration": _ece_summary(actual, probabilities, labels),
            "selective_performance_by_top_confidence_threshold": confidence_thresholds,
        }
    return result


def evaluate(dataset_dir, *, profile_path=None, output_path=None, seed=DEFAULT_SEED):
    dataset_dir = Path(dataset_dir)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    partition_doc = json.loads((dataset_dir / "partitions.json").read_text(encoding="utf-8"))
    evidence_doc = json.loads((dataset_dir / "observations.json").read_text(encoding="utf-8"))
    if manifest.get("dataset_version") != partition_doc.get("dataset_version"):
        raise ValueError("Manifest and partition dataset versions do not match.")
    for filename in (manifest["public_evidence_file"], manifest["partition_index_file"]):
        if _sha256(dataset_dir / filename) != manifest["files_sha256"][filename]:
            raise ValueError(f"SHA-256 mismatch for {filename}.")

    family_names = set().union(*map(set, manifest["scenario_families_by_partition"].values()))
    _walk_and_audit_public(evidence_doc, family_names)
    records = evidence_doc.get("observations")
    if not isinstance(records, list):
        raise ValueError("Public evidence must contain an observations list.")
    by_id = {record["investigation_id"]: record for record in records}
    if len(by_id) != len(records):
        raise ValueError("Duplicate investigation IDs in public evidence.")
    system = GeneralisedUERE()
    for record in records:
        system.interface.validate_record(record)
        system.registry.validate_mission(record["mission"])

    partitions = partition_doc.get("partitions", {})
    train_ids = partitions.get("train", [])
    test_ids = partitions.get("test", [])
    if not train_ids or not test_ids or set(train_ids) & set(test_ids):
        raise ValueError("Train and test partitions must be present and disjoint.")
    if not set(train_ids + test_ids).issubset(by_id):
        raise ValueError("A partition ID is absent from public evidence.")

    profile_doc = json.loads(Path(profile_path).read_text(encoding="utf-8")) if profile_path else {}
    profile = profile_doc.get("mission_profiles", {}).get("SYNTHETIC")
    if profile is None:
        raise ValueError("A SYNTHETIC rule profile is required for the transparent rule baseline.")

    # Train labels are the only labels used during model fitting. Test labels are
    # selected for scoring only after all test predictions have been generated.
    labels_path = dataset_dir / manifest["hidden_labels_file"]
    if _sha256(labels_path) != manifest["files_sha256"][manifest["hidden_labels_file"]]:
        raise ValueError("SHA-256 mismatch for hidden labels.")
    label_doc = json.loads(labels_path.read_text(encoding="utf-8"))
    if label_doc.get("dataset_version") != manifest["dataset_version"]:
        raise ValueError("Hidden labels dataset version does not match manifest.")
    label_map = label_doc.get("labels", {})
    train_y = [label_map[identifier] for identifier in train_ids]
    x_train = np.asarray([_feature_row(by_id[identifier]) for identifier in train_ids], dtype=float)
    x_test = np.asarray([_feature_row(by_id[identifier]) for identifier in test_ids], dtype=float)

    model = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        RandomForestClassifier(
            n_estimators=400,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=int(seed),
            n_jobs=1,
        ),
    )
    model.fit(x_train, train_y)
    rf_prediction = model.predict(x_test)
    raw_probabilities = model.predict_proba(x_test)
    rf_classes = model.named_steps["randomforestclassifier"].classes_
    probabilities = np.zeros((len(test_ids), len(BENCHMARK_CLASSES)), dtype=float)
    for column, label in enumerate(rf_classes):
        probabilities[:, BENCHMARK_CLASSES.index(label)] = raw_probabilities[:, column]
    rule_prediction = [
        _rule_prediction(by_id[identifier], profile) for identifier in test_ids
    ]
    majority_class = Counter(train_y).most_common(1)[0][0]
    majority_prediction = [majority_class] * len(test_ids)

    # Test truth is first indexed after the three prediction sets are fixed.
    test_y = [label_map[identifier] for identifier in test_ids]
    result = {
        "dataset_version": manifest["dataset_version"],
        "partition": "test",
        "train_count": len(train_ids),
        "test_count": len(test_ids),
        "train_scenario_families": manifest["scenario_families_by_partition"]["train"],
        "held_out_test_scenario_families": manifest["scenario_families_by_partition"]["test"],
        "scenario_family_disjointness_verified": manifest["family_partition_is_disjoint"],
        "class_counts_in_training_partition": dict(Counter(train_y)),
        "majority_class_from_training_partition": majority_class,
        "hidden_truth_features_passed_to_model_or_rule_inputs": False,
        "training_outcome_labels_used_as_supervised_targets": True,
        "test_labels_indexed_after_predictions": True,
        "input_file_sha256": {
            "observations.json": manifest["files_sha256"]["observations.json"],
            "partitions.json": manifest["files_sha256"]["partitions.json"],
            "labels.json": manifest["files_sha256"]["labels.json"],
        },
        "random_seed": int(seed),
        "environment": {"python_version": platform.python_version(), "scikit_learn_version": sklearn.__version__},
        "feature_names": list(FEATURES),
        "baselines": {
            "majority_class": _metrics(test_y, majority_prediction),
            "transparent_rule": {
                "profile_id": profile_doc.get("profile_id"),
                "rule": "no usable observations -> not_observed; primary candidate -> signal_detected; adequate fixed-profile observations without a primary candidate -> absence_supported_within_scope; otherwise inconclusive. It does not inspect independent-reference evidence and cannot predict missed_due_to_observation.",
                "metrics": _metrics(test_y, rule_prediction),
            },
            "random_forest": {
                "training_partition_only": True,
                "hyperparameters": {
                    "n_estimators": 400,
                    "min_samples_leaf": 2,
                    "class_weight": "balanced_subsample",
                    "random_state": int(seed),
                    "imputation": "median with missingness indicators",
                },
                "metrics": _metrics(test_y, rf_prediction, probabilities),
            },
        },
        "interpretation": "All baseline scores are comparisons on the synthetic IB1 held-out test partition. IB1 signal_detected labels directly inherit the primary detector candidate flag. No result measures real astronomical or mission performance.",
    }
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main():
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Evaluate majority, rule, and machine-learning baselines on IB1.")
    parser.add_argument("--dataset-dir", default=str(project_root / "data" / "benchmark" / "independent_v1"))
    parser.add_argument("--profile", default=str(project_root / "configs" / "independent_benchmark_uere_profile.json"))
    parser.add_argument("--output", default=str(project_root / "results" / "independent_benchmark" / "ib1_baseline_evaluation.json"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    result = evaluate(args.dataset_dir, profile_path=args.profile, output_path=args.output, seed=args.seed)
    print(json.dumps({
        "dataset_version": result["dataset_version"],
        "test_count": result["test_count"],
        "majority_accuracy": result["baselines"]["majority_class"]["accuracy"],
        "rule_accuracy": result["baselines"]["transparent_rule"]["metrics"]["accuracy"],
        "random_forest_accuracy": result["baselines"]["random_forest"]["metrics"]["accuracy"],
        "random_forest_macro_f1": result["baselines"]["random_forest"]["metrics"]["macro_f1"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
