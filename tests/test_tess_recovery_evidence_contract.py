"""Tests for the Stage 1 TESS calibration-evidence interface contract."""
import unittest

from unseen.tess_recovery_evidence_contract import (
    _wilson_interval,
    validate_tess_recovery_summary,
)


def valid_summary():
    lower, upper = _wilson_interval(8, 10)
    return {
        "schema_version": "1.0",
        "target_id": "TIC-123",
        "search_scope": "period=1-10d;depth=0.1-0.5%;duration=1-4h",
        "detector": {
            "name": "Astropy BLS",
            "version": "6.1.0",
            "config_sha256": "a" * 64,
        },
        "calibration": {
            "set_id": "TIC-123-cal-v1",
            "trial_ids": [f"cal-{i}" for i in range(10)],
            "n_trials": 10,
            "n_recovered": 8,
            "recovery_fraction": 0.8,
            "confidence_interval": {
                "method": "wilson_95",
                "lower": lower,
                "upper": upper,
            },
        },
        "provenance": {
            "product_sha256": {"sector-1.fits": "b" * 64},
            "pipeline_version": "test-pipeline-1",
            "retrieved_at": "2026-12-21T00:00:00Z",
        },
    }


class TessRecoveryEvidenceContractTests(unittest.TestCase):
    def validate(self, payload):
        return validate_tess_recovery_summary(
            payload,
            expected_target_id="TIC-123",
            expected_search_scope="period=1-10d;depth=0.1-0.5%;duration=1-4h",
        )

    def test_accepts_valid_provenance_complete_calibration_summary(self):
        result = self.validate(valid_summary())
        self.assertEqual(result["n_trials"], 10)
        self.assertEqual(result["n_recovered"], 8)
        self.assertAlmostEqual(result["recovery_fraction"], 0.8)

    def test_rejects_target_or_search_scope_mismatch(self):
        payload = valid_summary()
        payload["target_id"] = "TIC-OTHER"
        with self.assertRaisesRegex(ValueError, "target_id"):
            self.validate(payload)
        payload = valid_summary()
        payload["search_scope"] = "different-scope"
        with self.assertRaisesRegex(ValueError, "search_scope"):
            self.validate(payload)

    def test_rejects_confirmatory_truth_or_unknown_fields(self):
        payload = valid_summary()
        payload["injection_truth"] = [True] * 10
        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            self.validate(payload)

    def test_rejects_duplicate_or_mismatched_calibration_trials(self):
        payload = valid_summary()
        payload["calibration"]["trial_ids"][1] = "cal-0"
        with self.assertRaisesRegex(ValueError, "unique"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["n_trials"] = 9
        with self.assertRaisesRegex(ValueError, "equal"):
            self.validate(payload)

    def test_rejects_incorrect_recovery_fraction_and_confidence_interval(self):
        payload = valid_summary()
        payload["calibration"]["recovery_fraction"] = 0.7
        with self.assertRaisesRegex(ValueError, "recovery_fraction"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["confidence_interval"]["lower"] = 0.79
        with self.assertRaisesRegex(ValueError, "Wilson"):
            self.validate(payload)

    def test_rejects_missing_or_invalid_source_provenance(self):
        payload = valid_summary()
        payload["provenance"]["product_sha256"] = {}
        with self.assertRaisesRegex(ValueError, "product_sha256"):
            self.validate(payload)
        payload = valid_summary()
        payload["provenance"]["product_sha256"]["sector-1.fits"] = "not-a-hash"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.validate(payload)

    def test_rejects_nonpositive_or_inconsistent_counts(self):
        payload = valid_summary()
        payload["calibration"]["n_recovered"] = 11
        with self.assertRaisesRegex(ValueError, "between zero"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["n_trials"] = 0
        with self.assertRaisesRegex(ValueError, "positive integer"):
            self.validate(payload)


    def test_rejects_truth_leakage_in_every_nested_object(self):
        mutations = (
            ("detector", "injection_truth"),
            ("calibration", "confirmatory_labels"),
            ("calibration", "hidden_outcomes"),
            ("provenance", "ground_truth"),
        )
        for section, field in mutations:
            payload = valid_summary()
            payload[section][field] = ["must-not-enter"]
            with self.subTest(section=section, field=field):
                with self.assertRaisesRegex(ValueError, "unexpected fields"):
                    self.validate(payload)

    def test_rejects_timezone_naive_retrieval_timestamp(self):
        payload = valid_summary()
        payload["provenance"]["retrieved_at"] = "2026-12-21T00:00:00"
        with self.assertRaisesRegex(ValueError, "explicit timezone"):
            self.validate(payload)

    def test_rejects_unknown_confidence_interval_fields(self):
        payload = valid_summary()
        payload["calibration"]["confidence_interval"]["truth"] = "leak"
        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            self.validate(payload)


    def test_wilson_interval_is_ordered_and_bounded(self):
        for successes, trials in ((0, 10), (5, 10), (10, 10)):
            lower, upper = _wilson_interval(successes, trials)
            self.assertGreaterEqual(lower, 0.0)
            self.assertLessEqual(upper, 1.0)
            self.assertLessEqual(lower, upper)


    def test_rejects_non_string_detector_and_provenance_identity_fields(self):
        payload = valid_summary()
        payload["detector"]["name"] = 7
        with self.assertRaisesRegex(ValueError, "detector name and version"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["set_id"] = 17
        with self.assertRaisesRegex(ValueError, "set_id"):
            self.validate(payload)
        payload = valid_summary()
        payload["provenance"]["pipeline_version"] = 1
        with self.assertRaisesRegex(ValueError, "pipeline_version"):
            self.validate(payload)

    def test_rejects_non_string_expected_identity_arguments(self):
        payload = valid_summary()
        with self.assertRaisesRegex(ValueError, "expected_target_id"):
            validate_tess_recovery_summary(
                payload,
                expected_target_id=123,
                expected_search_scope="period=1-10d;depth=0.1-0.5%;duration=1-4h",
            )


if __name__ == "__main__":
    unittest.main()
