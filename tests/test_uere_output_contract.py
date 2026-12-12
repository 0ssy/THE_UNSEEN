"""Tests for strict UERE input provenance and assessment output validation."""

import json
import unittest
from pathlib import Path

from unseen.evidence_engine import EvidenceReasoningEngine
from unseen.evidence_models import EvidenceCase, ObservationMetrics, SignalEvidence


def make_case(*, candidate=False, observation=None, reference=None, validated=None, provenance=None):
    return EvidenceCase(
        investigation_id="OUT-1",
        target_id="TARGET-OUT-1",
        mission="SYNTHETIC",
        instrument="SIM",
        observation=observation or ObservationMetrics(
            observed_fraction=0.95,
            relative_sensitivity=1.0,
            noise_level=0.1,
            event_coverage=0.9,
            usable_observations=950,
            total_observations=1000,
        ),
        signal=SignalEvidence(
            candidate_present=candidate,
            independent_reference_candidate_present=reference,
            independent_reference_validated=validated,
        ),
        search_scope="periodic signal search within 2-10 days",
        provenance=provenance or {
            "source_files": ["fixture.csv"],
            "retrieved_at": "2026-12-12T00:00:00Z",
        },
    )


class ProvenanceJSONValidationTests(unittest.TestCase):
    def test_rejects_nonfinite_nested_provenance(self):
        case = make_case(provenance={"source": {"quality": float("nan")}})
        with self.assertRaisesRegex(ValueError, "non-finite"):
            case.validate()

    def test_rejects_path_objects_and_non_string_mapping_keys(self):
        with self.assertRaisesRegex(ValueError, "non-JSON"):
            make_case(provenance={"local_path": Path("data/file.fits")}).validate()
        with self.assertRaisesRegex(ValueError, "keys must be strings"):
            make_case(provenance={"nested": {1: "not a JSON object key"}}).validate()

    def test_accepts_nested_json_safe_provenance(self):
        case = make_case(provenance={
            "source_files": [{"name": "sector.fits", "sha256": "a" * 64}],
            "retrieved_at": "2026-12-12T00:00:00Z",
            "filtering": {"quality_zero": True, "excluded_rows": 10},
            "missing_fields": None,
        })
        case.validate()


class AssessmentOutputValidationTests(unittest.TestCase):
    def setUp(self):
        self.engine = EvidenceReasoningEngine()

    def test_engine_outputs_are_valid_and_json_serializable_for_primary_outcomes(self):
        cases = [
            make_case(candidate=True),
            make_case(candidate=False, observation=ObservationMetrics(
                observed_fraction=0.0,
                event_coverage=0.0,
                usable_observations=0,
                total_observations=100,
            )),
            make_case(candidate=False, observation=ObservationMetrics(
                observed_fraction=0.3,
                relative_sensitivity=0.3,
                noise_level=0.5,
                event_coverage=0.2,
                usable_observations=300,
                total_observations=1000,
            ), reference=True, validated=True),
            make_case(candidate=False, observation=ObservationMetrics(
                observed_fraction=0.3,
                relative_sensitivity=0.3,
                noise_level=0.5,
                event_coverage=0.2,
                usable_observations=300,
                total_observations=1000,
            )),
            make_case(candidate=False),
        ]
        for case in cases:
            with self.subTest(investigation_id=case.investigation_id, candidate=case.signal.candidate_present):
                assessment = self.engine.assess(case)
                assessment.validate()
                json.dumps(assessment.to_dict(), allow_nan=False)

    def test_rejects_unknown_status_vocabulary(self):
        result = self.engine.assess(make_case(candidate=True))
        result.signal_status = "planet_confirmed"
        with self.assertRaisesRegex(ValueError, "Unsupported signal_status"):
            result.validate()

    def test_rejects_signal_detected_without_primary_candidate_evidence(self):
        result = self.engine.assess(make_case(candidate=True))
        result.evidence_items = [
            item for item in result.evidence_items
            if item.get("item") != "candidate_present"
        ]
        with self.assertRaisesRegex(ValueError, "requires candidate_present=true"):
            result.validate()

    def test_rejects_missed_outcome_without_validated_reference(self):
        result = self.engine.assess(make_case(
            candidate=False,
            observation=ObservationMetrics(
                observed_fraction=0.3,
                relative_sensitivity=0.3,
                noise_level=0.5,
                event_coverage=0.2,
                usable_observations=300,
                total_observations=1000,
            ),
            reference=True,
            validated=True,
        ))
        result.evidence_items = [
            item for item in result.evidence_items
            if item.get("item") != "independent_reference_validated"
        ]
        with self.assertRaisesRegex(ValueError, "requires a primary non-detection"):
            result.validate()

    def test_rejects_absence_without_explicit_scope_profile(self):
        result = self.engine.assess(make_case(candidate=True))
        result.signal_status = "absence_supported_within_scope"
        result.absence_conclusion = "supported_within_scope"
        result.observation_quality = "adequate_under_configured_profile"
        result.confidence = "conditional_on_configured_profile"
        with self.assertRaisesRegex(ValueError, "complete scoped profile"):
            result.validate()

    def test_rejects_nonfinite_assessment_provenance(self):
        result = self.engine.assess(make_case(candidate=True))
        result.provenance["bad"] = float("inf")
        with self.assertRaisesRegex(ValueError, "non-finite"):
            result.to_dict()


if __name__ == "__main__":
    unittest.main()
