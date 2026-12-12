"""Tests for the separately generated IB1-OOD1 stress evaluation."""

import json
import tempfile
import unittest
from pathlib import Path

from unseen.generate_ib1_ood_stress import DATASET_VERSION, FAMILIES, generate
from unseen.evaluate_independent_benchmark import evaluate


ROOT = Path(__file__).resolve().parents[1]


class IB1OODStressTests(unittest.TestCase):
    def test_generation_is_reproducible_and_family_labels_are_hidden(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            a = generate(first, per_family=30, seed=20261213)
            b = generate(second, per_family=30, seed=20261213)
            for name in ("observations.json", "labels.json", "partitions.json", "manifest.json"):
                self.assertEqual((Path(first) / name).read_bytes(), (Path(second) / name).read_bytes())
            self.assertEqual(a["files_sha256"], b["files_sha256"])
            evidence = json.loads((Path(first) / "observations.json").read_text())
            labels = json.loads((Path(first) / "labels.json").read_text())
            serialized = json.dumps(evidence)
            for forbidden in ("physical_signal_present", "scenario_family", "label_basis", "ground_truth"):
                self.assertNotIn(forbidden, serialized)
            for family in FAMILIES:
                self.assertNotIn(family, serialized)
            self.assertEqual(len(labels["labels"]), 4 * 30)
            self.assertEqual(a["dataset_version"], DATASET_VERSION)

    def test_ood_evaluation_uses_frozen_profile_without_loading_truth_into_uere(self):
        profile = ROOT / "configs" / "independent_benchmark_uere_profile.json"
        with tempfile.TemporaryDirectory() as root:
            generate(root, per_family=60, seed=20261213)
            result = evaluate(root, split="test", profile_path=profile)
        self.assertEqual(result["dataset_version"], DATASET_VERSION)
        self.assertEqual(result["assessment_count"], 4 * 60)
        self.assertFalse(result["ground_truth_passed_to_reasoning_engine"])
        self.assertTrue(result["leakage_audit"]["ground_truth_loaded_after_assessment"])
        self.assertEqual(set(result["held_out_scenario_families"]), set(FAMILIES))
        self.assertIn("accuracy", result["metrics"])
        self.assertEqual(result["metrics"]["evaluation_count"], 4 * 60)
        self.assertIn("false_absence_count", result["metrics"])
        self.assertGreaterEqual(result["metrics"]["false_absence_count"], 0)
        self.assertLessEqual(result["metrics"]["false_absence_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
