"""Leakage-audited evaluation for the held-out IB1 family partition."""

import argparse
import hashlib
import json
from pathlib import Path

from unseen.evidence_engine import ReasoningConfig
from unseen.generalise_evidence import BENCHMARK_CLASSES, GeneralisedUERE


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assert_unique(values, name):
    if len(values) != len(set(values)):
        raise ValueError(f"Duplicate {name} identifiers detected.")


def audit_public_evidence(evidence_document, system, family_names):
    if not isinstance(evidence_document, dict) or not isinstance(evidence_document.get("observations"), list):
        raise ValueError("Evidence document must contain an observations list.")
    records = evidence_document["observations"]
    ids = [record.get("investigation_id") for record in records]
    _assert_unique(ids, "evidence")
    forbidden_keys = {
        "physical_signal_present", "physical_signal_depth_fraction",
        "physical_period_days", "scenario_family", "quality_mode_for_audit",
        "label_basis", "ground_truth", "truth", "split", "label",
    }
    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in forbidden_keys:
                    raise ValueError(f"Hidden field leaked into public evidence: {key}")
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(evidence_document)
    serialized = json.dumps(evidence_document)
    for family in family_names:
        if family in serialized:
            raise ValueError(f"Scenario-family name leaked into public evidence: {family}")
    for record in records:
        system.interface.validate_record(record)
        system.registry.validate_mission(record["mission"])
    return records


def evaluate(dataset_dir, *, split="test", profile_path=None, output_path=None):
    dataset_dir = Path(dataset_dir)
    evidence_path = dataset_dir / "observations.json"
    labels_path = dataset_dir / "labels.json"
    partitions_path = dataset_dir / "partitions.json"
    manifest_path = dataset_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Verify only public evidence and partition metadata before assessment.
    # The hidden labels file must not be opened or hashed until afterward.
    for filename in (manifest["public_evidence_file"], manifest["partition_index_file"]):
        expected = manifest["files_sha256"][filename]
        if sha256(dataset_dir / filename) != expected:
            raise ValueError(f"SHA-256 mismatch for {filename}; regenerate or restore the exact benchmark build.")

    evidence_document = json.loads(evidence_path.read_text(encoding="utf-8"))
    partition_document = json.loads(partitions_path.read_text(encoding="utf-8"))
    if partition_document.get("dataset_version") != manifest["dataset_version"]:
        raise ValueError("Partition index version does not match benchmark manifest.")
    if split not in partition_document.get("partitions", {}):
        raise ValueError(f"Unknown partition {split!r}.")

    profile = {}
    if profile_path is not None:
        profile = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    config = ReasoningConfig(mission_profiles=profile.get("mission_profiles", {}))
    system = GeneralisedUERE(reasoning_config=config)
    family_names = set().union(*map(set, manifest["scenario_families_by_partition"].values()))
    records = audit_public_evidence(evidence_document, system, family_names)

    all_ids = {record["investigation_id"] for record in records}
    split_ids = set(partition_document["partitions"][split])
    _assert_unique(partition_document["partitions"][split], f"{split} partition")
    if not split_ids.issubset(all_ids):
        raise ValueError(f"{split} partition contains IDs absent from public evidence.")
    selected_records = [record for record in records if record["investigation_id"] in split_ids]
    if len(selected_records) != len(split_ids):
        raise ValueError("Partition selection did not map one-to-one to evidence records.")

    # Critical boundary: assessment is completed using public evidence only.
    assessments = system.assess_records(selected_records)

    # Ground truth is read only after all assessment calls have returned.
    if sha256(labels_path) != manifest["files_sha256"][manifest["hidden_labels_file"]]:
        raise ValueError("SHA-256 mismatch for hidden labels; regenerate or restore the exact benchmark build.")
    labels_document = json.loads(labels_path.read_text(encoding="utf-8"))
    if labels_document.get("dataset_version") != manifest["dataset_version"]:
        raise ValueError("Label-file version does not match benchmark manifest.")
    expected_labels = labels_document.get("labels")
    if not isinstance(expected_labels, dict):
        raise ValueError("Hidden label file must contain a labels mapping.")
    test_truth = {identifier: expected_labels[identifier] for identifier in split_ids if identifier in expected_labels}
    metrics = system.evaluator.evaluate(assessments, test_truth)
    if metrics.get("evaluation_count") != len(split_ids):
        raise ValueError("Some selected cases lacked an eligible ground-truth label.")

    recalls = [metrics["per_class_metrics"][label]["recall"] for label in BENCHMARK_CLASSES]
    metrics["balanced_accuracy"] = sum(recalls) / len(recalls) if recalls else 0.0
    confusion = metrics["confusion_matrix"]
    absence_label = "absence_supported_within_scope"
    false_absence_count = sum(
        confusion[truth][absence_label]
        for truth in BENCHMARK_CLASSES
        if truth != absence_label
    )
    metrics["false_absence_count"] = false_absence_count
    metrics["false_absence_rate"] = false_absence_count / len(assessments)
    predicted_labels = [label for label in BENCHMARK_CLASSES if label != "inconclusive"]
    covered_count = sum(
        confusion[truth][prediction]
        for truth in BENCHMARK_CLASSES
        for prediction in predicted_labels
    )
    correct_covered_count = sum(
        confusion[label][label] for label in predicted_labels
    )
    metrics["inconclusive_as_abstention"] = {
        "abstention_count": len(assessments) - covered_count,
        "abstention_rate": (len(assessments) - covered_count) / len(assessments),
        "coverage": covered_count / len(assessments),
        "covered_count": covered_count,
        "selective_accuracy": correct_covered_count / covered_count if covered_count else None,
        "definition": "A UERE inconclusive outcome is counted as an abstention. Coverage is the fraction assigned one of the other four outcomes; selective accuracy is exact-label accuracy among those covered cases.",
    }
    prediction_counts = {}
    error_counts_by_pair = {}
    misclassified_cases = []
    false_absence_cases = []
    hidden_truth = labels_document.get("truth", {})
    for result in assessments:
        predicted = result["assessment"]["signal_status"]
        prediction_counts[predicted] = prediction_counts.get(predicted, 0) + 1
        identifier = result["investigation_id"]
        actual = expected_labels[identifier]
        if predicted != actual:
            pair = f"{actual}->{predicted}"
            error_counts_by_pair[pair] = error_counts_by_pair.get(pair, 0) + 1
            hidden = hidden_truth.get(identifier, {})
            case_error = {
                "investigation_id": identifier,
                "true_label": actual,
                "predicted_label": predicted,
                "scenario_family": hidden.get("scenario_family"),
                "physical_signal_present": hidden.get("physical_signal_present"),
                "physical_signal_depth_fraction": hidden.get("physical_signal_depth_fraction"),
                "observation_quality_adequate_under_ib1_rule": hidden.get(
                    "observation_quality_adequate_under_ib1_rule"
                ),
                "profile_eligible_anchor_stratum": hidden.get(
                    "profile_eligible_anchor_stratum"
                ),
                "label_basis": hidden.get("label_basis"),
            }
            misclassified_cases.append(case_error)
            if predicted == absence_label and actual != absence_label:
                false_absence_cases.append(case_error)

    output = {
        "dataset_version": manifest["dataset_version"],
        "partition": split,
        "held_out_scenario_families": manifest["scenario_families_by_partition"][split],
        "scenario_family_disjointness_verified": manifest["family_partition_is_disjoint"],
        "assessment_count": len(assessments),
        "ground_truth_passed_to_reasoning_engine": False,
        "evaluation_profile": profile.get("profile_id", "synthetic-defaults-without-absence-authorization"),
        "prediction_counts": prediction_counts,
        "metrics": metrics,
        "error_audit": {
            "misclassification_count": len(misclassified_cases),
            "error_counts_by_true_to_predicted_label": error_counts_by_pair,
            "misclassified_cases": misclassified_cases,
            "false_absence_count": len(false_absence_cases),
            "false_absence_cases": false_absence_cases,
            "note": "Case-level hidden truth is joined only after all assessments have completed; these fields are audit outputs and are never passed to the reasoning engine.",
        },
        "leakage_audit": {
            "public_evidence_schema_validated": True,
            "hidden_truth_fields_absent": True,
            "scenario_family_names_absent_from_evidence": True,
            "sha256_fingerprints_verified": True,
            "ground_truth_loaded_after_assessment": True,
        },
        "interpretation": "Results are a controlled IB1 simulator evaluation for the selected family-held-out partition. They do not measure real mission or astronomical performance.",
    }
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def main():
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Evaluate UERE on IB1 after a leakage audit.")
    parser.add_argument("--dataset-dir", default=str(project_root / "data" / "benchmark" / "independent_v1"))
    parser.add_argument("--split", choices=("train", "validation", "test"), default="test")
    parser.add_argument("--profile", default=str(project_root / "configs" / "independent_benchmark_uere_profile.json"))
    parser.add_argument("--output", default=str(project_root / "results" / "independent_benchmark" / "ib1_test_evaluation.json"))
    args = parser.parse_args()
    output = evaluate(args.dataset_dir, split=args.split, profile_path=args.profile, output_path=args.output)
    print(json.dumps({
        "dataset_version": output["dataset_version"],
        "partition": output["partition"],
        "assessment_count": output["assessment_count"],
        "accuracy": output["metrics"].get("accuracy"),
        "balanced_accuracy": output["metrics"].get("balanced_accuracy"),
        "macro_f1": output["metrics"].get("macro_f1"),
        "ground_truth_passed_to_reasoning_engine": output["ground_truth_passed_to_reasoning_engine"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
