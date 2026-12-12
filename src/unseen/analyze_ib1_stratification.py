"""Post-hoc observation-condition and error analysis for frozen IB1 test cases.

This module does not tune the UERE profile. It re-assesses the frozen test
partition with the recorded profile, opens hidden labels only after every
assessment has been produced, and reports descriptive rank-quartile slices.
The quartiles are descriptive of this one held-out simulator partition.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from unseen.evidence_engine import ReasoningConfig
from unseen.generalise_evidence import BENCHMARK_CLASSES, GeneralisedUERE


STRATIFICATION_FIELDS = (
    ("observed_fraction", "observation"),
    ("relative_sensitivity", "observation"),
    ("noise_level", "observation"),
    ("event_coverage", "observation"),
    ("largest_gap_days", "observation"),
    ("cadence_days", "observation"),
)


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _metrics(truth, predictions):
    labels = list(BENCHMARK_CLASSES)
    report = classification_report(
        truth, predictions, labels=labels, output_dict=True, zero_division=0
    )
    matrix = confusion_matrix(truth, predictions, labels=labels)
    return {
        "count": len(truth),
        "accuracy": float(accuracy_score(truth, predictions)) if truth else None,
        "macro_f1": float(report["macro avg"]["f1-score"]) if truth else None,
        "per_class": {
            label: {
                "precision": float(report[label]["precision"]),
                "recall": float(report[label]["recall"]),
                "f1": float(report[label]["f1-score"]),
                "support": int(report[label]["support"]),
            }
            for label in labels
        },
        "confusion_matrix": {
            label: {guess: int(value) for guess, value in zip(labels, row)}
            for label, row in zip(labels, matrix)
        },
    }


def _bootstrap_intervals(truth, predictions, *, resamples=2000, seed=20261212):
    """Percentile intervals from paired case bootstrap; descriptive for this test set."""
    if not truth:
        return {"resamples": resamples, "seed": seed, "accuracy_95_percentile_interval": None,
                "macro_f1_95_percentile_interval": None}
    actual = np.asarray(truth, dtype=object)
    predicted = np.asarray(predictions, dtype=object)
    rng = np.random.default_rng(seed)
    accuracy_values = np.empty(resamples, dtype=float)
    f1_values = np.empty(resamples, dtype=float)
    labels = list(BENCHMARK_CLASSES)
    for index in range(resamples):
        sample = rng.integers(0, len(actual), size=len(actual))
        accuracy_values[index] = accuracy_score(actual[sample], predicted[sample])
        f1_values[index] = f1_score(
            actual[sample], predicted[sample], labels=labels, average="macro", zero_division=0
        )
    return {
        "method": "paired non-parametric case bootstrap with replacement; percentile interval",
        "resamples": resamples,
        "seed": seed,
        "accuracy_95_percentile_interval": [float(value) for value in np.percentile(accuracy_values, [2.5, 97.5])],
        "macro_f1_95_percentile_interval": [float(value) for value in np.percentile(f1_values, [2.5, 97.5])],
        "warning": "Intervals quantify resampling variation within this fixed simulator test set; they do not cover simulator or domain-model uncertainty.",
    }


def _rank_quartiles(rows, field, source):
    usable = []
    for row in rows:
        values = row["record"].get(source) or {}
        value = values.get(field)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and np.isfinite(value):
            usable.append((float(value), row["investigation_id"], row))
    usable.sort(key=lambda item: (item[0], item[1]))
    groups = np.array_split(np.asarray(usable, dtype=object), 4)
    output = []
    for index, group in enumerate(groups, start=1):
        selected = list(group)
        if not selected:
            output.append({"quartile": index, "count": 0, "minimum": None, "maximum": None, "metrics": None})
            continue
        values = [item[0] for item in selected]
        cases = [item[2] for item in selected]
        output.append({
            "quartile": index,
            "count": len(cases),
            "minimum": min(values),
            "maximum": max(values),
            "metrics": _metrics(
                [case["truth"] for case in cases],
                [case["prediction"] for case in cases],
            ),
        })
    return {
        "field": field,
        "source": source,
        "method": "rank quartiles; sorted by value then investigation_id; ties may span adjacent quartiles",
        "excluded_missing_or_non_numeric": len(rows) - len(usable),
        "quartiles": output,
    }


def analyze(dataset_dir, *, profile_path, output_path=None):
    dataset_dir = Path(dataset_dir)
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    partitions = json.loads((dataset_dir / "partitions.json").read_text(encoding="utf-8"))
    evidence_path = dataset_dir / manifest["public_evidence_file"]
    partition_path = dataset_dir / manifest["partition_index_file"]
    labels_path = dataset_dir / manifest["hidden_labels_file"]

    for filename, path in (
        (manifest["public_evidence_file"], evidence_path),
        (manifest["partition_index_file"], partition_path),
    ):
        if _sha256(path) != manifest["files_sha256"][filename]:
            raise ValueError(f"SHA-256 mismatch for {filename}.")

    evidence_doc = json.loads(evidence_path.read_text(encoding="utf-8"))
    records = evidence_doc.get("observations")
    if not isinstance(records, list):
        raise ValueError("Public evidence must contain an observations list.")
    ids = [record.get("investigation_id") for record in records]
    if None in ids or len(ids) != len(set(ids)):
        raise ValueError("Public evidence contains missing or duplicate investigation IDs.")

    test_ids = partitions.get("partitions", {}).get("test")
    if not isinstance(test_ids, list) or len(test_ids) != len(set(test_ids)):
        raise ValueError("Test partition is missing or contains duplicate IDs.")
    by_id = {record["investigation_id"]: record for record in records}
    if not set(test_ids).issubset(by_id):
        raise ValueError("Test partition references missing public evidence.")

    profile = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    system = GeneralisedUERE(
        reasoning_config=ReasoningConfig(mission_profiles=profile.get("mission_profiles", {}))
    )
    selected = [by_id[identifier] for identifier in test_ids]
    # No labels are opened or supplied until all test assessments are complete.
    assessments = system.assess_records(selected)
    predictions = {
        item["investigation_id"]: item["assessment"]["signal_status"]
        for item in assessments
    }

    if _sha256(labels_path) != manifest["files_sha256"][manifest["hidden_labels_file"]]:
        raise ValueError("SHA-256 mismatch for hidden labels.")
    label_doc = json.loads(labels_path.read_text(encoding="utf-8"))
    labels = label_doc.get("labels")
    if not isinstance(labels, dict):
        raise ValueError("Hidden labels file must contain a labels mapping.")
    if any(identifier not in labels for identifier in test_ids):
        raise ValueError("One or more test cases have no hidden label.")

    rows = [
        {
            "investigation_id": identifier,
            "record": by_id[identifier],
            "truth": labels[identifier],
            "prediction": predictions[identifier],
        }
        for identifier in test_ids
    ]
    overall = _metrics(
        [row["truth"] for row in rows],
        [row["prediction"] for row in rows],
    )
    slices = [
        _rank_quartiles(rows, field, source)
        for field, source in STRATIFICATION_FIELDS
    ]
    bootstrap = _bootstrap_intervals(
        [row["truth"] for row in rows],
        [row["prediction"] for row in rows],
    )
    errors = []
    for row in rows:
        if row["truth"] == row["prediction"]:
            continue
        observation = row["record"].get("observation") or {}
        signal = row["record"].get("signal") or {}
        errors.append({
            "investigation_id": row["investigation_id"],
            "truth": row["truth"],
            "prediction": row["prediction"],
            "observation": {
                field: observation.get(field)
                for field, _ in STRATIFICATION_FIELDS
            },
            "candidate_present": signal.get("candidate_present"),
            "independent_reference_candidate_present": signal.get("independent_reference_candidate_present"),
            "independent_reference_validated": signal.get("independent_reference_validated"),
        })

    output = {
        "dataset_version": manifest["dataset_version"],
        "partition": "test",
        "profile_id": profile.get("profile_id"),
        "assessment_count": len(assessments),
        "ground_truth_passed_to_reasoning_engine": False,
        "overall_metrics": overall,
        "overall_metric_bootstrap_intervals": bootstrap,
        "observation_condition_stratification": slices,
        "misclassified_cases": errors,
        "audit": {
            "public_evidence_hash_verified": True,
            "partition_hash_verified": True,
            "hidden_label_hash_verified_after_assessment": True,
            "test_family_holdout_preserved": True,
            "profile_was_not_tuned_by_this_analysis": True,
        },
        "interpretation": (
            "Post-hoc descriptive slices of one frozen, family-held-out IB1 test partition. "
            "Rank quartiles are not independent experiments; small groups and tied values "
            "limit interpretation. These results describe the simulator, not astronomical "
            "or mission performance. No thresholds or model parameters are selected here."
        ),
    }
    if output_path:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Stratify frozen IB1 test errors by observation conditions.")
    parser.add_argument("--dataset-dir", default=str(root / "data" / "benchmark" / "independent_v1"))
    parser.add_argument("--profile", default=str(root / "configs" / "independent_benchmark_uere_profile.json"))
    parser.add_argument("--output", default=str(root / "results" / "independent_benchmark" / "ib1_stratified_analysis.json"))
    args = parser.parse_args()
    result = analyze(args.dataset_dir, profile_path=args.profile, output_path=args.output)
    print(json.dumps({
        "dataset_version": result["dataset_version"],
        "partition": result["partition"],
        "assessment_count": result["assessment_count"],
        "overall_accuracy": result["overall_metrics"]["accuracy"],
        "misclassified_cases": len(result["misclassified_cases"]),
        "stratification_dimensions": len(result["observation_condition_stratification"]),
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
