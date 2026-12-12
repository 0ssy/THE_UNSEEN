"""Regression tests for the Bayesian follow-up information-gain experiment."""

import tempfile
import unittest
from pathlib import Path

from unseen.evaluate_bayesian_follow_up_seed_sensitivity import evaluate_seed_sensitivity
from unseen.evaluate_bayesian_follow_up_ib1 import (
    apply_action,
    evaluate,
    expected_information_gain,
    initialize_bayesian_state,
    posterior_probability,
    update_bayesian_state,
)
from unseen.generate_independent_benchmark import generate


ROOT = Path(__file__).resolve().parents[1]


class BayesianFollowUpTests(unittest.TestCase):
    def setUp(self):
        self.metrics = {
            "observed_fraction": 0.45,
            "relative_sensitivity": 0.48,
            "noise_level": 0.42,
            "event_coverage": 0.35,
        }

    def test_posterior_responds_to_measurement_evidence(self):
        low = posterior_probability(-1.0, self.metrics, seed=7, draws=64)
        high = posterior_probability(7.0, self.metrics, seed=7, draws=64)
        self.assertGreater(high, low)
        self.assertGreaterEqual(low, 0.0)
        self.assertLessEqual(high, 1.0)

    def test_primary_non_detection_posterior_is_finite_under_untruncated_likelihood(self):
        posterior = posterior_probability(4.9, self.metrics, seed=12, draws=64)
        self.assertTrue(0.0 < posterior < 1.0)

    def test_expected_information_gain_is_finite_nonnegative_and_deterministic(self):
        state = initialize_bayesian_state(
            0.0, self.metrics, seed=91, draws=64,
        )
        first = expected_information_gain(state, self.metrics, "coverage", seed=91, draws=64)
        second = expected_information_gain(state, self.metrics, "coverage", seed=91, draws=64)
        self.assertEqual(first, second)
        self.assertTrue(first >= 0.0)
        self.assertLess(first, 1.0)

    def test_sequential_update_preserves_normalized_latent_weights(self):
        state = initialize_bayesian_state(
            1.0, self.metrics, seed=18, draws=64,
        )
        updated = update_bayesian_state(state, 2.0, apply_action(self.metrics, "coverage"))
        self.assertTrue(0.0 < updated["p_present"] < 1.0)
        self.assertAlmostEqual(float(updated["latent_weights"].sum()), 1.0, places=10)
        self.assertEqual(len(updated["depth_particles"]), 64)

    def test_actions_change_only_their_declared_metric(self):
        updated = apply_action(self.metrics, "sensitivity")
        self.assertGreater(updated["relative_sensitivity"], self.metrics["relative_sensitivity"])
        self.assertEqual(updated["observed_fraction"], self.metrics["observed_fraction"])
        self.assertEqual(updated["noise_level"], self.metrics["noise_level"])
        self.assertEqual(updated["event_coverage"], self.metrics["event_coverage"])

    def test_end_to_end_uses_hidden_truth_only_for_simulation_and_scoring(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "dataset"
            generate(dataset, per_family=40, seed=811)
            first = evaluate(dataset, split="test", seed=20261214, budget=3.0, draws=32)
            second = evaluate(dataset, split="test", seed=20261214, budget=3.0, draws=32)
        self.assertGreater(first["evaluation_count"], 0)
        self.assertEqual(first["evaluation_count"], second["evaluation_count"])
        self.assertEqual(first["strategies"], second["strategies"])
        self.assertFalse(first["decision_boundary"]["ground_truth_passed_to_action_policy"])
        self.assertTrue(first["decision_boundary"]["initial_posteriors_and_first_actions_frozen_before_hidden_labels_opened"])
        self.assertTrue(first["decision_boundary"]["hidden_truth_used_only_by_followup_measurement_simulator_and_final_scoring"])
        self.assertTrue(first["decision_boundary"]["hidden_physical_depth_not_used_by_followup_simulator"])
        self.assertTrue(first["decision_boundary"]["followup_signal_parameters_sampled_from_current_model_posterior"])
        self.assertEqual(
            set(first["strategies"]),
            {"no_followup", "random", "largest_quality_gap", "legacy_recommender", "expected_information_gain"},
        )
        for report in first["strategies"].values():
            self.assertLessEqual(report["mean_simulated_cost_units"], 3.0)
            self.assertGreaterEqual(report["metrics"]["brier_score"], 0.0)
            self.assertLessEqual(report["metrics"]["brier_score"], 1.0)

    def test_multi_seed_sensitivity_is_reproducible_and_keeps_decision_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sensitivity.json"
            first = evaluate_seed_sensitivity(
                output,
                dataset_seeds=(1001, 1002),
                per_family=40,
                policy_seed=2026,
                budget=3.0,
                draws=8,
            )
            saved = output.read_text(encoding="utf-8")
            second = evaluate_seed_sensitivity(
                None,
                dataset_seeds=(1001, 1002),
                per_family=40,
                policy_seed=2026,
                budget=3.0,
                draws=8,
            )
        self.assertEqual(first, second)
        self.assertEqual(saved, output.read_text(encoding="utf-8"))
        self.assertEqual(first["dataset_seeds"], [1001, 1002])
        self.assertEqual(first["expected_information_gain_vs_random"]["seed_count"], 2)
        self.assertEqual(len(first["seed_results"]), 2)
        self.assertTrue(first["decision_boundary"]["ground_truth_passed_to_action_policy"] is False)
        for item in first["seed_results"]:
            self.assertTrue(item["decision_boundary"]["initial_posteriors_and_first_actions_frozen_before_hidden_labels_opened"])
            self.assertTrue(item["decision_boundary"]["hidden_truth_used_only_by_followup_measurement_simulator_and_final_scoring"])
        self.assertIn("population_sd", first["aggregate"]["expected_information_gain"]["brier_score"])


if __name__ == "__main__":
    unittest.main()
