"""Regression tests for UERE validation and conservative interpretation."""

import copy
import unittest

from unseen.evidence_engine import EvidenceReasoningEngine, ReasoningConfig
from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence
from unseen.generalise_evidence import (
    CrossMissionComparator,
    GeneralisedUERE,
    ObservationEvidenceInterface,
)


def make_case(
    *, mission="SYNTHETIC", instrument="SIM", observation=None,
    candidate=False, signal_set=True, scope="periodic signal search",
    provenance=None, reference=None, reference_validated=None,
):
    return EvidenceCase(
        investigation_id="CASE-1",
        target_id="TARGET-1",
        mission=mission,
        instrument=instrument,
        observation=observation or ObservationMetrics(
            observed_fraction=0.95,
            relative_sensitivity=1.0,
            noise_level=0.1,
            event_coverage=0.9,
            largest_gap_days=0.2,
            cadence_days=0.02,
            usable_observations=950,
            total_observations=1000,
        ),
        signal=SignalEvidence(
            candidate_present=candidate,
            independent_reference_candidate_present=reference,
            independent_reference_validated=reference_validated,
        ) if signal_set else None,
        search_scope=scope,
        provenance=provenance or {"processing_history": ["raw", "normalised"]},
    )


class EvidenceValidationTests(unittest.TestCase):
    def test_rejects_nonfinite_or_out_of_range_metrics(self):
        for kwargs in (
            {"observed_fraction": float("nan")},
            {"relative_sensitivity": 1.01},
            {"noise_level": float("inf")},
            {"cadence_days": 0},
            {"usable_observations": -1},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    ObservationMetrics(**kwargs).validate()

    def test_window_coverage_and_usable_cadence_fraction_are_not_conflated(self):
        obs = ObservationMetrics(
            observed_fraction=0.9,
            usable_observations=4,
            total_observations=100,
        )
        # A planned observing window may be mostly covered while many
        # individual cadences are unusable (e.g. quality flags).
        obs.validate()

    def test_rejects_invalid_candidate_type_and_empty_scope(self):
        with self.assertRaisesRegex(ValueError, "candidate_present"):
            SignalEvidence(candidate_present="false").validate()
        case = make_case(scope="  ")
        with self.assertRaisesRegex(ValueError, "search_scope"):
            case.validate()


class EvidenceOutcomeTests(unittest.TestCase):
    def setUp(self):
        self.engine = EvidenceReasoningEngine()

    def status(self, case, engine=None):
        return (engine or self.engine).assess(case)

    def test_signal_detected(self):
        result = self.status(make_case(candidate=True))
        self.assertEqual(result.signal_status, "signal_detected")

    def test_not_observed_is_not_confused_with_poor_quality(self):
        result = self.status(make_case(observation=ObservationMetrics(
            observed_fraction=0.0, event_coverage=0.0,
            usable_observations=0, total_observations=100,
        )))
        self.assertEqual(result.signal_status, "not_observed")
        self.assertEqual(result.observation_quality, "unusable")
        self.assertEqual(result.absence_conclusion, "not_supported")

    def test_explicitly_validated_profile_can_support_absence_only_within_scope(self):
        config = ReasoningConfig(mission_profiles={
            "SYNTHETIC": {
                "profile_id": "controlled-test-v1",
                "absence_supported_within_scope": True,
            }
        })
        result = self.status(make_case(candidate=False), EvidenceReasoningEngine(config))
        self.assertEqual(result.signal_status, "absence_supported_within_scope")
        self.assertEqual(result.absence_conclusion, "supported_within_scope")
        self.assertEqual(result.search_scope, "periodic signal search")
        self.assertEqual(result.provenance["assessment_profile"], "controlled-test-v1")

    def test_poor_observation_without_independent_reference_is_inconclusive(self):
        poor = ObservationMetrics(
            observed_fraction=0.3,
            relative_sensitivity=0.3,
            noise_level=0.5,
            event_coverage=0.2,
            usable_observations=300,
            total_observations=1000,
        )
        result = self.status(make_case(observation=poor, candidate=False))
        self.assertEqual(result.signal_status, "inconclusive")
        self.assertIn("incomplete_observation_coverage", result.limiting_factors)
        self.assertIn("insufficient_sensitivity", result.limiting_factors)
        self.assertEqual(result.absence_conclusion, "not_supported")
        self.assertIn("non_detection_with_inadequate_observation", result.limiting_factors)

    def test_independent_reference_and_poor_current_observation_support_missed_outcome(self):
        poor = ObservationMetrics(
            observed_fraction=0.3,
            relative_sensitivity=0.3,
            noise_level=0.5,
            event_coverage=0.2,
            usable_observations=300,
            total_observations=1000,
        )
        result = self.status(make_case(observation=poor, candidate=False, reference=True, reference_validated=True))
        self.assertEqual(result.signal_status, "missed_due_to_observation")
        self.assertIn("independent_reference_detected_signal_not_found_in_current_search", result.limiting_factors)

    def test_unvalidated_reference_candidate_is_not_enough_to_assert_missed(self):
        poor = ObservationMetrics(observed_fraction=0.3, relative_sensitivity=0.3,
            noise_level=0.5, event_coverage=0.2, usable_observations=300,
            total_observations=1000)
        result = self.status(make_case(observation=poor, candidate=False, reference=True))
        self.assertEqual(result.signal_status, "inconclusive")

    def test_independent_reference_disagreement_is_not_called_absence(self):
        result = self.status(make_case(candidate=False, reference=True))
        self.assertEqual(result.signal_status, "inconclusive")
        self.assertEqual(result.confidence, "conflicting_evidence")
        self.assertIn("independent_reference_conflicts_with_current_search", result.limiting_factors)

    def test_missing_metrics_are_unknown_not_quality_failures(self):
        partial = ObservationMetrics(
            observed_fraction=0.9,
            relative_sensitivity=None,
            noise_level=0.1,
            event_coverage=0.8,
            usable_observations=90,
            total_observations=100,
        )
        result = self.status(make_case(observation=partial, candidate=False))
        self.assertEqual(result.signal_status, "inconclusive")
        self.assertEqual(result.observation_quality, "partially_assessed")
        self.assertIn("unknown_relative_sensitivity", result.limiting_factors)
        self.assertNotIn("insufficient_sensitivity", result.limiting_factors)

    def test_real_missions_do_not_inherit_synthetic_thresholds(self):
        poor = ObservationMetrics(
            observed_fraction=0.2,
            relative_sensitivity=0.1,
            noise_level=0.8,
            event_coverage=0.1,
            usable_observations=20,
            total_observations=100,
        )
        result = self.status(make_case(mission="TESS", instrument="SPOC", observation=poor))
        self.assertEqual(result.signal_status, "inconclusive")
        self.assertEqual(result.observation_quality, "measured_not_yet_calibrated")
        self.assertNotIn("insufficient_sensitivity", result.limiting_factors)

    def test_real_mission_profile_can_assess_but_is_opt_in(self):
        config = ReasoningConfig(mission_profiles={
            "TESS:SPOC": {
                "profile_id": "tess-spoc-search-v1",
                "min_observed_fraction": 0.8,
                "min_relative_sensitivity": 0.5,
                "max_noise_level": 0.3,
                "min_event_coverage": 0.7,
                "absence_supported_within_scope": False,
            }
        })
        poor = ObservationMetrics(observed_fraction=0.2, relative_sensitivity=0.1,
            noise_level=0.8, event_coverage=0.1, usable_observations=20,
            total_observations=100)
        result = self.status(make_case(mission="TESS", instrument="SPOC", observation=poor, reference=True, reference_validated=True), EvidenceReasoningEngine(config))
        self.assertEqual(result.signal_status, "missed_due_to_observation")
        self.assertEqual(result.provenance["assessment_profile"], "tess-spoc-search-v1")

    def test_incomplete_profile_cannot_support_absence(self):
        config = ReasoningConfig(mission_profiles={
            "TESS": {
                "profile_id": "incomplete-profile",
                "min_observed_fraction": 0.8,
                "absence_supported_within_scope": True,
            }
        })
        result = self.status(make_case(mission="TESS", instrument="SPOC", candidate=False), EvidenceReasoningEngine(config))
        self.assertEqual(result.signal_status, "inconclusive")
        self.assertEqual(result.observation_quality, "partially_assessed")
        self.assertIn("profile_threshold_undefined_noise_level", result.limiting_factors)

    def test_positive_candidate_with_no_usable_observations_abstains(self):
        result = self.status(make_case(
            candidate=True,
            observation=ObservationMetrics(usable_observations=0, total_observations=100),
        ))
        self.assertEqual(result.signal_status, "inconclusive")
        self.assertIn("candidate_reported_without_usable_observations", result.limiting_factors)

    def test_full_measurement_and_processing_provenance_is_preserved(self):
        result = self.status(make_case(provenance={
            "mission": "spoofed",
            "processing_history": ["download", "quality_filter", "normalize"],
            "source_product": "product-123",
        }))
        self.assertEqual(result.provenance["mission"], "SYNTHETIC")
        self.assertEqual(result.provenance["source_provenance"]["processing_history"], ["download", "quality_filter", "normalize"])
        evidence_names = {item["item"] for item in result.evidence_items}
        self.assertIn("largest_gap_days", evidence_names)
        self.assertIn("cadence_days", evidence_names)


class IngestionAndComparisonTests(unittest.TestCase):
    def setUp(self):
        self.interface = ObservationEvidenceInterface()

    def test_ground_truth_is_rejected_from_evidence_record(self):
        record = {
            "investigation_id": "I1", "target_id": "T1", "mission": "SYNTHETIC",
            "instrument": "SIM", "search_scope": "scope",
            "observation": {"usable_observations": 1},
            "ground_truth": {"label": "signal_detected"},
        }
        with self.assertRaisesRegex(ValueError, "Ground truth"):
            self.interface.validate_record(record)

    def test_missing_scope_and_unknown_mission_rejected(self):
        record = {"investigation_id": "I1", "target_id": "T1", "mission": "TESS",
            "instrument": "SPOC", "observation": {"usable_observations": 1}}
        with self.assertRaisesRegex(ValueError, "search_scope"):
            self.interface.validate_record(record)
        system = GeneralisedUERE()
        with self.assertRaisesRegex(ValueError, "not registered"):
            system.assess_records([{**record, "search_scope": "scope", "mission": "UNKNOWN"}])

    def test_cross_mission_outputs_explain_conditions_without_false_comparability(self):
        system = GeneralisedUERE()
        record_a = {
            "investigation_id": "A", "target_id": "T", "comparison_group_id": "G",
            "mission": "TESS", "instrument": "SPOC", "search_scope": "same period range",
            "observation": {"observed_fraction": 0.9, "relative_sensitivity": 0.8,
                "noise_level": 0.2, "event_coverage": 0.8, "largest_gap_days": 1.0,
                "cadence_days": 0.01, "usable_observations": 90, "total_observations": 100},
            "signal": {"candidate_present": True},
            "provenance": {"scope_definition_id": "period-search-v1", "metric_semantics": {
                "observed_fraction": "fraction_of_scope_covered", "cadence_days": "days_between_samples"}},
        }
        record_b = copy.deepcopy(record_a)
        record_b.update({"investigation_id": "B", "mission": "KEPLER", "instrument": "Kepler-Photometer"})
        record_b["signal"] = {"candidate_present": False}
        record_b["observation"].update({"observed_fraction": 0.7, "relative_sensitivity": 0.4,
            "noise_level": 0.4, "event_coverage": 0.6, "largest_gap_days": 3.0,
            "cadence_days": 0.02, "usable_observations": 70})
        result = system.assess_records([record_a, record_b])
        comparisons = CrossMissionComparator().compare(result)
        self.assertEqual(len(comparisons), 1)
        comparison = comparisons[0]
        self.assertTrue(comparison["search_scope_compatible"])
        self.assertFalse(comparison["outcome_consistent"])
        self.assertTrue(comparison["metric_comparison"]["observed_fraction"]["comparable"])
        self.assertAlmostEqual(comparison["metric_comparison"]["observed_fraction"]["range"], 0.2)
        self.assertFalse(comparison["metric_comparison"]["relative_sensitivity"]["comparable"])
        self.assertIsNone(comparison["metric_comparison"]["relative_sensitivity"]["range"])

    def test_cross_mission_comparison_requires_same_source_or_explicit_crossmatch(self):
        system = GeneralisedUERE()
        first = {
            "investigation_id": "A", "target_id": "TIC 101", "comparison_group_id": "G",
            "mission": "TESS", "instrument": "SPOC", "search_scope": "same variability scope",
            "observation": {"observed_fraction": 0.9, "noise_level": 0.2},
            "signal": {"candidate_present": True},
            "provenance": {"scope_definition_id": "variability-v1", "metric_semantics": {
                "observed_fraction": "same-target-window-fraction", "noise_level": "same-noise-metric"}},
        }
        second = copy.deepcopy(first)
        second.update({"investigation_id": "B", "target_id": "KIC 202"})
        second["mission"] = "KEPLER"
        assessed = system.assess_records([first, second])
        comparison = CrossMissionComparator().compare(assessed)[0]
        self.assertTrue(comparison["search_scope_compatible"])
        self.assertFalse(comparison["target_identity_compatible"])
        self.assertFalse(comparison["comparison_eligible"])
        self.assertFalse(comparison["metric_comparison"]["observed_fraction"]["comparable"])

        first["provenance"]["comparison_target_id"] = "GaiaDR3Source:987654321"
        second["provenance"]["comparison_target_id"] = "GaiaDR3Source:987654321"
        assessed = system.assess_records([first, second])
        comparison = CrossMissionComparator().compare(assessed)[0]
        self.assertTrue(comparison["target_identity_compatible"])
        self.assertTrue(comparison["comparison_eligible"])


if __name__ == "__main__":
    unittest.main()
