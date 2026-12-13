"""Tests for IB1-OOD1.1 profile-compatible anchor stress evaluation."""

import json
import tempfile
import unittest
from pathlib import Path

from unseen.generate_ib1_ood_stress_v1_1 import DATASET_VERSION, FAMILIES, generate
from unseen.evaluate_independent_benchmark import evaluate


ROOT = Path(__file__).resolve().parents[1]


class IB1OODStressV11Tests(unittest.TestCase):
    def test_generation_is_reproducible_and_keeps_anchor_labels_hidden(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            a = generate(first, per_family=100, seed=20261220)
            b = generate(second, per_family=100, seed=20261220)
            for name in ("observations.json", "labels.json", "partitions.json", "manifest.json"):
                self.assertEqual(
                    (Path(first) / name).read_bytes(),
                    (Path(second) / name).read_bytes(),
                )
            evidence = json.loads((Path(first) / "observations.json").read_text())
            labels = json.loads((Path(first) / "labels.json").read_text())
            serialized = json.dumps(evidence)
            for forbidden in (
                "physical_signal_present",
                "scenario_family",
                "label_basis",
                "ground_truth",
                "profile_eligible_anchor_stratum",
                "_profile_anchor",
            ):
                self.assertNotIn(forbidden, serialized)
            for family in FAMILIES:
                self.assertNotIn(family, serialized)
            self.assertEqual(len(labels["labels"]), 4 * 100)
            self.assertEqual(a["dataset_version"], DATASET_VERSION)
            self.assertEqual(a["files_sha256"], b["files_sha256"])
            self.assertGreater(a["profile_eligible_anchor_count"], 80)

    def test_frozen_profile_evaluation_has_material_scoped_absence_support(self):
        profile = ROOT / "configs" / "independent_benchmark_uere_profile.json"
        with tempfile.TemporaryDirectory() as root:
            manifest = generate(root, per_family=250, seed=20261220)
            result = evaluate(root, split="test", profile_path=profile)

        self.assertEqual(result["dataset_version"], DATASET_VERSION)
        self.assertEqual(result["assessment_count"], 1000)
        self.assertFalse(result["ground_truth_passed_to_reasoning_engine"])
        self.assertTrue(result["leakage_audit"]["ground_truth_loaded_after_assessment"])
        self.assertEqual(set(result["held_out_scenario_families"]), set(FAMILIES))
        self.assertGreaterEqual(
            manifest["label_counts_by_partition"]["test"]["absence_supported_within_scope"],
            50,
        )
        self.assertGreaterEqual(manifest["profile_eligible_anchor_count"], 200)
        self.assertIn("false_absence_count", result["metrics"])
        self.assertIn("balanced_accuracy", result["metrics"])
        self.assertIn("macro_f1", result["metrics"])
        self.assertIn("absence_supported_within_scope", result["metrics"]["per_class_metrics"])
        self.assertEqual(
            result["error_audit"]["false_absence_count"],
            result["metrics"]["false_absence_count"],
        )
        self.assertEqual(
            len(result["error_audit"]["false_absence_cases"]),
            result["metrics"]["false_absence_count"],
        )
        self.assertTrue(
            all(
                item["true_label"] != "absence_supported_within_scope"
                and item["predicted_label"] == "absence_supported_within_scope"
                for item in result["error_audit"]["false_absence_cases"]
            )
        )


if __name__ == "__main__":
    unittest.main()
