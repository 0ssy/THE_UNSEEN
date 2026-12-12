"""Tests for the frozen IB1 post-hoc stratification analysis."""

import json
import tempfile
import unittest
from pathlib import Path

from unseen.analyze_ib1_stratification import analyze


ROOT = Path(__file__).resolve().parents[1]


class IB1StratifiedAnalysisTests(unittest.TestCase):
    def test_frozen_test_partition_is_stratified_without_label_leakage(self):
        dataset = ROOT / "data" / "benchmark" / "independent_v1"
        profile = ROOT / "configs" / "independent_benchmark_uere_profile.json"
        with tempfile.TemporaryDirectory() as temporary:
            output_path = Path(temporary) / "stratified.json"
            result = analyze(dataset, profile_path=profile, output_path=output_path)
            saved = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertEqual(result["assessment_count"], 500)
        self.assertEqual(result["overall_metrics"]["count"], 500)
        self.assertFalse(result["ground_truth_passed_to_reasoning_engine"])
        self.assertTrue(result["audit"]["hidden_label_hash_verified_after_assessment"])
        self.assertEqual(len(result["observation_condition_stratification"]), 6)
        for dimension in result["observation_condition_stratification"]:
            self.assertEqual(sum(q["count"] for q in dimension["quartiles"]), 500)
            self.assertEqual(len(dimension["quartiles"]), 4)
        self.assertEqual(saved["overall_metrics"], result["overall_metrics"])
        self.assertEqual(
            result["overall_metrics"]["accuracy"],
            0.934,
        )
        self.assertEqual(len(result["misclassified_cases"]), 33)
        intervals = result["overall_metric_bootstrap_intervals"]
        self.assertEqual(intervals["resamples"], 2000)
        for key in ("accuracy_95_percentile_interval", "macro_f1_95_percentile_interval"):
            lower, upper = intervals[key]
            self.assertGreaterEqual(lower, 0.0)
            self.assertLessEqual(upper, 1.0)
            self.assertLessEqual(lower, upper)


if __name__ == "__main__":
    unittest.main()
