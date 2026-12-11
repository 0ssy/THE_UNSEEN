"""Reproducibility and leakage-control tests for benchmark IB1."""

import json
import tempfile
import unittest
from pathlib import Path

from unseen.generate_independent_benchmark import (
    DATASET_VERSION,
    FAMILY_SPLITS,
    OUTCOMES,
    generate,
)
from unseen.evaluate_independent_benchmark import evaluate
from unseen.evaluate_independent_baselines import evaluate as evaluate_baselines
from unseen.evaluate_follow_up_ib1 import evaluate as evaluate_follow_up


class IndependentBenchmarkTests(unittest.TestCase):
    def test_same_seed_reproduces_bytes_and_hashes(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            manifest_a = generate(first, per_family=24, seed=713)
            manifest_b = generate(second, per_family=24, seed=713)
            for filename in ("observations.json", "labels.json", "partitions.json", "manifest.json"):
                self.assertEqual(
                    (Path(first) / filename).read_bytes(),
                    (Path(second) / filename).read_bytes(),
                )
            self.assertEqual(manifest_a["files_sha256"], manifest_b["files_sha256"])

    def test_changed_seed_changes_evidence_and_labels(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            a = generate(first, per_family=24, seed=713)
            b = generate(second, per_family=24, seed=714)
            self.assertNotEqual(a["files_sha256"]["observations.json"], b["files_sha256"]["observations.json"])

    def test_public_evidence_has_no_truth_labels_or_family_identifiers(self):
        with tempfile.TemporaryDirectory() as root:
            generate(root, per_family=120, seed=20261205)
            evidence = json.loads((Path(root) / "observations.json").read_text())
            label_doc = json.loads((Path(root) / "labels.json").read_text())
            public_json = json.dumps(evidence)
            hidden_names = (
                "physical_signal_present", "physical_signal_depth_fraction",
                "observation_quality_adequate_under_ib1_rule", "label_basis",
                "scenario_family", "quality_mode_for_audit",
            )
            for field in hidden_names:
                self.assertNotIn(field, public_json)
            for family in set().union(*map(set, FAMILY_SPLITS.values())):
                self.assertNotIn(family, public_json)
            self.assertEqual(set(label_doc["labels"].values()) & set(OUTCOMES), set(OUTCOMES))
            evidence_ids = {record["investigation_id"] for record in evidence["observations"]}
            self.assertEqual(evidence_ids, set(label_doc["labels"]))
            partitions = json.loads((Path(root) / "partitions.json").read_text())["partitions"]
            self.assertEqual(set().union(*map(set, partitions.values())), evidence_ids)
            self.assertTrue(all(not (set(partitions[a]) & set(partitions[b]))
                for a in partitions for b in partitions if a != b))

    def test_partitions_are_disjoint_and_test_families_are_held_out(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = generate(root, per_family=120, seed=20261205)
            family_sets = [set(families) for families in manifest["scenario_families_by_partition"].values()]
            for index, first in enumerate(family_sets):
                for second in family_sets[index + 1:]:
                    self.assertTrue(first.isdisjoint(second))
            labels = json.loads((Path(root) / "labels.json").read_text())["truth"]
            test_families = set(manifest["scenario_families_by_partition"]["test"])
            test_records = [item for item in labels.values() if item["split"] == "test"]
            self.assertEqual({item["scenario_family"] for item in test_records}, test_families)
            self.assertEqual({item["scenario_family"] for item in labels.values() if item["split"] == "train"} & test_families, set())
            test_labels = {item["label"] for item in test_records}
            self.assertEqual(test_labels, set(OUTCOMES))
            self.assertEqual(manifest["dataset_version"], DATASET_VERSION)
            self.assertTrue(manifest["leakage_controls"]["ground_truth_loaded_only_after_assessment"])

    def test_public_observation_records_have_standardized_evidence_shape(self):
        with tempfile.TemporaryDirectory() as root:
            generate(root, per_family=12, seed=5)
            evidence = json.loads((Path(root) / "observations.json").read_text())
            required = {"investigation_id", "target_id", "mission", "instrument", "observation", "search_scope"}
            for record in evidence["observations"]:
                self.assertTrue(required.issubset(record))
                self.assertNotIn("label", record)
                self.assertNotIn("ground_truth", record)
                self.assertIsInstance(record["observation"], dict)

    def test_held_out_evaluation_audits_before_joining_labels(self):
        project_root = Path(__file__).resolve().parents[1]
        profile = project_root / "configs" / "independent_benchmark_uere_profile.json"
        with tempfile.TemporaryDirectory() as root:
            generate(root, per_family=30, seed=811)
            result = evaluate(root, split="test", profile_path=profile)
            self.assertEqual(result["partition"], "test")
            self.assertEqual(result["assessment_count"], 60)
            self.assertFalse(result["ground_truth_passed_to_reasoning_engine"])
            self.assertTrue(result["leakage_audit"]["ground_truth_loaded_after_assessment"])
            self.assertIn("balanced_accuracy", result["metrics"])
            self.assertIn("inconclusive_as_abstention", result["metrics"])
            self.assertEqual(set(result["held_out_scenario_families"]), set(FAMILY_SPLITS["test"]))

    def test_baselines_use_train_labels_and_report_probability_and_abstention_metrics(self):
        project_root = Path(__file__).resolve().parents[1]
        profile = project_root / "configs" / "independent_benchmark_uere_profile.json"
        with tempfile.TemporaryDirectory() as root:
            generate(root, per_family=60, seed=912)
            result = evaluate_baselines(root, profile_path=profile, seed=37)
            self.assertEqual(result["dataset_version"], DATASET_VERSION)
            self.assertEqual(result["test_count"], 120)
            self.assertTrue(result["scenario_family_disjointness_verified"])
            self.assertFalse(result["hidden_truth_features_passed_to_model_or_rule_inputs"])
            self.assertTrue(result["training_outcome_labels_used_as_supervised_targets"])
            self.assertTrue(result["test_labels_indexed_after_predictions"])
            self.assertEqual(
                set(result["baselines"]),
                {"majority_class", "transparent_rule", "random_forest"},
            )
            rf_metrics = result["baselines"]["random_forest"]["metrics"]
            self.assertIn("macro_roc_auc_ovr", rf_metrics["probability_metrics"])
            self.assertIn("inconclusive_as_abstention", rf_metrics)
            self.assertIn(
                "selective_performance_by_top_confidence_threshold",
                rf_metrics["probability_metrics"],
            )
            self.assertEqual(
                len(rf_metrics["probability_metrics"]["selective_performance_by_top_confidence_threshold"]),
                5,
            )
            self.assertIn("confusion_matrix", result["baselines"]["majority_class"])

    def test_follow_up_evaluation_uses_public_recommendations_and_reports_limits(self):
        with tempfile.TemporaryDirectory() as root:
            generate(root, per_family=30, seed=1031)
            result = evaluate_follow_up(root, seed=19)
            correctness = result["primary_recommendation_correctness"]
            self.assertEqual(result["evaluation_count"], 60)
            self.assertFalse(result["ground_truth_or_labels_passed_to_recommender"])
            self.assertTrue(result["recommendations_generated_before_hidden_labels_opened"])
            self.assertEqual(
                correctness["primary_hit_count"] + correctness["primary_miss_count"],
                correctness["initially_inadequate_count"],
            )
            self.assertEqual(result["information_gain"]["status"], "not_estimable")
            self.assertEqual(
                result["deterministic_quality_follow_up_budget_sweep"]["budget_results"]["0"]["recommender"]["simulated_action_units"],
                0,
            )


if __name__ == "__main__":
    unittest.main()
