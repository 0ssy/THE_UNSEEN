import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / "configs" / "stage1_tess_non_detection_protocol_v1.json"
FRAMING_PATH = ROOT / "docs" / "stage1_scientific_framing_and_literature_review.md"
DESIGN_PATH = ROOT / "docs" / "stage1_preregistered_research_protocol.md"


class Stage1ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
        cls.framing = FRAMING_PATH.read_text(encoding="utf-8")
        cls.design = DESIGN_PATH.read_text(encoding="utf-8")

    def test_protocol_is_versioned_and_not_misrepresented_as_confirmatory(self):
        self.assertEqual(self.protocol["protocol_id"], "UERE-TESS-ND-01")
        self.assertEqual(self.protocol["protocol_version"], "1.0")
        self.assertEqual(self.protocol["status"], "design_specification_not_confirmatory")

    def test_research_question_and_hypotheses_are_falsifiable(self):
        self.assertIn("TESS target", self.protocol["research_question"])
        self.assertIn("conventional completeness-based interpretation", self.protocol["research_question"])
        self.assertEqual(
            self.protocol["hypotheses"]["primary"]["endpoint"],
            "unsupported_scoped_absence_rate_on_positive_injected_trials",
        )
        self.assertEqual(
            self.protocol["hypotheses"]["primary"]["direction"],
            "uere_lower_than_conventional_baseline",
        )

    def test_both_arms_receive_identical_public_evidence_and_uere_cannot_see_truth(self):
        arms = self.protocol["study_arms"]
        self.assertIn("same_public_observations", arms["conventional_baseline"]["inputs"])
        self.assertIn("same_public_observations", arms["uere"]["inputs"])
        self.assertIn("same_public_observations", arms["conventional_baseline"]["inputs"])
        self.assertIn("same_public_observations", arms["uere"]["inputs"])
        self.assertTrue({
            "injection_truth", "hidden_labels", "future_observations",
            "post_search_evaluation_results"
        }.issubset(set(arms["uere"]["forbidden_inputs"])))

    def test_holdout_is_by_target_and_truth_is_joined_after_predictions(self):
        split = self.protocol["split"]
        self.assertEqual(split["unit"], "target")
        self.assertTrue(split["all_sectors_for_target_same_partition"])
        self.assertEqual(split["truth_join"], "after_both_arms_outputs_are_written_and_hashed")
        self.assertTrue(split["no_detector_output_based_target_selection"])
        self.assertTrue(split["heldout_target_calibration_trials_disjoint_from_confirmatory_trials"])

    def test_categorical_uere_is_not_scored_as_probabilistic(self):
        calibration = self.protocol["probability_calibration"]
        self.assertFalse(calibration["uere_probability_output_available"])
        self.assertFalse(calibration["brier_score_allowed_for_uere"])
        self.assertFalse(calibration["expected_calibration_error_allowed_for_uere"])

    def test_no_quiet_controls_or_catalogue_non_match_labels_are_invented(self):
        labels = self.protocol["reference_label_rules"]
        self.assertEqual(labels["quiet_controls_admitted"], 0)
        self.assertIn("not_a_quiet", labels["catalogue_non_match"])
        self.assertIn("host_level_positive", labels["confirmed_host"])

    def test_claim_boundaries_are_explicit(self):
        prohibited = set(self.protocol["prohibited_claims"])
        self.assertIn("physical_absence_of_planets", prohibited)
        self.assertIn("TESS_wide_or_population_wide_completeness", prohibited)
        self.assertIn("agency_endorsement_or_independent_scientific_validation", prohibited)

    def test_signal_domain_is_explicit_and_marked_provisional(self):
        domain = self.protocol["signal_domain"]
        self.assertEqual(domain["period_days"], [1.0, 2.0, 4.0, 7.0, 10.0])
        self.assertEqual(domain["transit_depth_fraction"], [0.001, 0.003, 0.005])
        self.assertEqual(domain["duration_hours"], [1.0, 2.0, 4.0])
        self.assertIn("proposed", domain["domain_status"])

    def test_human_readable_documents_and_review_gate_exist(self):
        for token in ("Stage 1 acceptance criteria", "References", "not a systematic review"):
            self.assertIn(token, self.framing)
        for token in ("Gate 1", "Gate 2", "Gate 3", "Gate 4", "Gate 5"):
            self.assertIn(token, self.design)
        self.assertIn("No quiet-star control is admitted", self.design)

    def test_documented_primary_endpoint_matches_machine_readable_protocol(self):
        self.assertIn("unsupported scoped-absence rate", self.design.lower())
        self.assertIn(self.protocol["primary_endpoint"]["name"], json.dumps(self.protocol))


    def test_literature_map_names_closest_tess_systems(self):
        for system in ("LEO-Vetter", "SPOC", "QLP", "TEV"):
            self.assertIn(system, self.framing)
        self.assertIn("not an exhaustive systematic review", self.framing.lower())

    def test_recovery_evidence_contract_is_documented_as_interface_not_integration(self):
        self.assertIn("tess_recovery_evidence_contract.py", self.design)
        self.assertIn("does not yet consume", self.design)
        self.assertIn("truth-field leakage", self.design)


    def test_machine_readable_protocol_points_to_validated_recovery_contract(self):
        contract = self.protocol["stage_1_interface_contract"]
        self.assertEqual(contract["status"], "specified_and_unit_tested_not_integrated_into_uere_engine")
        self.assertTrue(contract["calibration_only"])
        self.assertFalse(contract["truth_and_confirmatory_labels_allowed"])
        self.assertEqual(contract["granularity"],
                         "one_empirical_recovery_summary_per_period_depth_duration_signal_cell")
        self.assertIn("signal_cells_unique", contract["constraints"])
        self.assertIn("calibration_trial_ids_unique_across_cells", contract["constraints"])
        self.assertIn("EvidenceReasoningEngine", " ".join(self.protocol["implementation_gaps"]))


    def test_scoping_review_has_reproducible_search_and_screening_record(self):
        for phrase in ("Literature search and screening record", "2026-12-21",
                       "Kepler DR25 injection recovery completeness",
                       "TESS Exoplanet Vetter TEV TCE catalogue",
                       "LEO-Vetter TESS flux pixel level vetting"):
            self.assertIn(phrase, self.framing)
        self.assertIn("not a PRISMA-style systematic review", self.framing)
        self.assertIn("independent design-review sign-off remains an external gate", self.framing)


    def test_machine_readable_literature_map_matches_documented_comparators(self):
        literature = self.protocol["literature_review"]
        self.assertEqual(literature["status"], "focused_scoping_review_not_systematic")
        self.assertEqual(literature["primary_quantitative_comparator"],
                         "conventional_target_specific_injection_recovery")
        for system in ("SPOC", "QLP", "TEV", "LEO-Vetter"):
            self.assertIn(system, literature["adjacent_comparators"])
        for doi in ("10.3847/1538-3881/ae070a", "10.3847/2515-5172/abca2e",
                    "10.1117/12.2312898"):
            self.assertTrue(any(doi in reference for reference in self.protocol["references"]))


if __name__ == "__main__":
    unittest.main()
