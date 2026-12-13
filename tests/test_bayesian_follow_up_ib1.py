"""Regression tests for the Bayesian follow-up information-gain experiment."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from unseen.evaluate_bayesian_follow_up_seed_sensitivity import evaluate_seed_sensitivity
from unseen.evaluate_bayesian_follow_up_misspecification import (
    evaluate_model_misspecification,
)
from unseen.evaluate_bayesian_follow_up_ib1 import (
    _followup_measurement,
    _run_policy,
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

    def test_posterior_confidence_stops_before_followup_without_using_hidden_truth(self):
        initial = {
            "p_present": 0.99,
            "depth_particles": np.asarray([0.01]),
            "event_count_particles": np.asarray([5]),
            "latent_weights": np.asarray([1.0]),
        }
        public_state = {
            "scenario_id": "stop-test",
            "metrics": dict(self.metrics),
            "detection_statistic": 0.0,
        }
        quality_rule = {
            "observed_fraction_min": 0.65,
            "relative_sensitivity_min": 0.55,
            "noise_level_max": 0.25,
            "event_coverage_min": 0.55,
        }
        reports = [
            _run_policy(
                "expected_information_gain",
                public_state,
                initial,
                truth_present=truth,
                quality_rule=quality_rule,
                seed=91,
                budget=3.0,
                draws=16,
                initial_action="coverage",
                posterior_confidence_threshold=0.95,
            )
            for truth in (False, True)
        ]
        self.assertEqual(reports[0], reports[1])
        self.assertEqual(reports[0]["actions"], [])
        self.assertEqual(reports[0]["stop_reason"], "posterior_confident")
        self.assertEqual(reports[0]["simulated_cost_units"], 0.0)

    def test_eig_value_threshold_can_stop_before_spending_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "dataset"
            generate(dataset, per_family=40, seed=813)
            report = evaluate(
                dataset,
                split="test",
                seed=20261214,
                budget=3.0,
                draws=16,
                minimum_eig_per_cost=1e6,
            )
        eig = report["strategies"]["expected_information_gain"]
        self.assertEqual(eig["mean_simulated_cost_units"], 0.0)
        self.assertEqual(eig["action_counts"], {})
        self.assertEqual(sum(eig["stop_reason_counts"].values()), eig["case_count"])
        self.assertIn("expected_information_gain_below_threshold", eig["stop_reason_counts"])

    def test_stopping_thresholds_are_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "dataset"
            generate(dataset, per_family=30, seed=814)
            with self.assertRaisesRegex(ValueError, "minimum_eig_per_cost"):
                evaluate(dataset, minimum_eig_per_cost=-0.1, draws=8)
            with self.assertRaisesRegex(ValueError, "posterior_confidence_threshold"):
                evaluate(dataset, posterior_confidence_threshold=0.5, draws=8)
            with self.assertRaisesRegex(ValueError, "posterior_confidence_threshold"):
                evaluate(dataset, posterior_confidence_threshold=1.0, draws=8)

    def test_followup_measurement_supports_deterministic_outcome_mismatch(self):
        state = {
            "depth_particles": np.asarray([0.01]),
            "event_count_particles": np.asarray([5]),
            "latent_weights": np.asarray([1.0]),
        }
        matched_a = _followup_measurement(True, state, self.metrics, seed=91)
        matched_b = _followup_measurement(True, state, self.metrics, seed=91)
        high_noise = _followup_measurement(
            True, state, self.metrics, seed=91, noise_scale=1.5
        )
        weak_signal = _followup_measurement(
            True, state, self.metrics, seed=91, signal_scale=0.5
        )
        heavy_tail = _followup_measurement(
            True, state, self.metrics, seed=91,
            noise_distribution="student_t", student_t_df=3.0,
        )
        self.assertEqual(matched_a, matched_b)
        self.assertNotEqual(matched_a, high_noise)
        self.assertNotEqual(matched_a, weak_signal)
        self.assertNotEqual(matched_a, heavy_tail)

    def test_evaluation_reports_actual_outcome_model_separately_from_policy_model(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "dataset"
            generate(dataset, per_family=40, seed=812)
            matched = evaluate(
                dataset, split="test", seed=20261214, budget=1.0, draws=16
            )
            mismatched = evaluate(
                dataset,
                split="test",
                seed=20261214,
                budget=1.0,
                draws=16,
                outcome_noise_scale=1.5,
                outcome_signal_scale=0.7,
                outcome_noise_distribution="student_t",
                outcome_student_t_df=3.0,
            )
        self.assertEqual(
            matched["initial_posterior_metrics"],
            mismatched["initial_posterior_metrics"],
        )
        self.assertEqual(
            mismatched["followup_outcome_model"]["noise_distribution"],
            "student_t",
        )
        self.assertEqual(
            mismatched["followup_outcome_model"]["noise_scale_multiplier"], 1.5
        )
        self.assertEqual(
            mismatched["followup_outcome_model"]["signal_mean_scale_multiplier"], 0.7
        )
        self.assertTrue(mismatched["followup_outcome_model"]["policy_likelihood_unchanged"])
        self.assertFalse(mismatched["decision_boundary"]["ground_truth_passed_to_action_policy"])

    def test_model_misspecification_report_is_reproducible_and_paired_by_dataset_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "misspecification.json"
            first = evaluate_model_misspecification(
                output,
                dataset_seeds=(2001, 2002),
                per_family=30,
                policy_seed=2027,
                budget=1.0,
                draws=8,
                scenario_names=("matched", "combined_mismatch"),
            )
            saved = json.loads(output.read_text(encoding="utf-8"))
            second = evaluate_model_misspecification(
                None,
                dataset_seeds=(2001, 2002),
                per_family=30,
                policy_seed=2027,
                budget=1.0,
                draws=8,
                scenario_names=("matched", "combined_mismatch"),
            )
        self.assertEqual(first, second)
        self.assertEqual(saved, first)
        self.assertEqual(first["dataset_seeds"], [2001, 2002])
        self.assertEqual(set(first["aggregate"]), {"matched", "combined_mismatch"})
        self.assertEqual(first["paired_policy_comparisons"]["matched"]["seed_count"], 2)
        for item in first["seed_results"]:
            matched = item["scenario_results"]["matched"]
            mismatch = item["scenario_results"]["combined_mismatch"]
            self.assertEqual(
                matched["initial_posterior_metrics"],
                mismatch["initial_posterior_metrics"],
            )
            self.assertFalse(mismatch["decision_boundary"]["ground_truth_passed_to_action_policy"])
        self.assertIn(
            "population_sd",
            first["aggregate"]["combined_mismatch"]["expected_information_gain"]["brier_score"],
        )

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
        self.assertEqual(json.loads(saved), first)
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
