"""Tests for the Stage 1 TESS per-signal-cell calibration evidence contract."""
import unittest

from unseen.tess_recovery_evidence_contract import (
    _wilson_interval,
    validate_tess_recovery_summary,
)


EXPECTED_SCOPE = "period=1-10d;depth=0.1-0.5%;duration=1-4h"


def make_cell(cell_id, period, depth, duration, successes, trials, prefix):
    lower, upper = _wilson_interval(successes, trials)
    return {
        "cell_id": cell_id,
        "period_days": period,
        "transit_depth_fraction": depth,
        "duration_hours": duration,
        "trial_ids": [f"{prefix}-{i}" for i in range(trials)],
        "n_trials": trials,
        "n_recovered": successes,
        "recovery_fraction": successes / trials,
        "confidence_interval": {
            "method": "wilson_95",
            "lower": lower,
            "upper": upper,
        },
    }


def valid_summary():
    return {
        "schema_version": "1.0",
        "target_id": "TIC-123",
        "search_scope": EXPECTED_SCOPE,
        "detector": {
            "name": "Astropy BLS",
            "version": "6.1.0",
            "config_sha256": "a" * 64,
        },
        "calibration": {
            "set_id": "TIC-123-cal-v1",
            "random_seed": 20261221,
            "injection_config_sha256": "c" * 64,
            "cells": [
                make_cell("p2-d01-t1", 2, 0.001, 1, 8, 10, "cal-a"),
                make_cell("p4-d03-t2", 4, 0.003, 2, 6, 10, "cal-b"),
            ],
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
            expected_search_scope=EXPECTED_SCOPE,
        )

    def test_accepts_per_signal_cell_provenance_complete_summary(self):
        result = self.validate(valid_summary())
        self.assertEqual(len(result["cells"]), 2)
        self.assertAlmostEqual(result["cells"][0]["recovery_fraction"], 0.8)
        self.assertEqual(result["cells"][1]["period_days"], 4.0)
        self.assertEqual(result["random_seed"], 20261221)

    def test_rejects_target_or_search_scope_mismatch(self):
        payload = valid_summary()
        payload["target_id"] = "TIC-OTHER"
        with self.assertRaisesRegex(ValueError, "target_id"):
            self.validate(payload)
        payload = valid_summary()
        payload["search_scope"] = "different-scope"
        with self.assertRaisesRegex(ValueError, "search_scope"):
            self.validate(payload)

    def test_rejects_truth_leakage_at_top_level_and_nested_levels(self):
        mutations = (
            (None, "injection_truth"),
            ("detector", "injection_truth"),
            ("calibration", "confirmatory_labels"),
            ("calibration", "hidden_outcomes"),
            ("provenance", "ground_truth"),
            ("cells", "truth"),
        )
        for section, field in mutations:
            payload = valid_summary()
            if section == "cells":
                payload["calibration"]["cells"][0][field] = "leak"
            elif section is None:
                payload[field] = [True, False]
            else:
                payload[section][field] = ["must-not-enter"]
            with self.subTest(section=section, field=field):
                with self.assertRaisesRegex(ValueError, "unexpected fields"):
                    self.validate(payload)

    def test_rejects_duplicate_cell_ids_signal_cells_and_trial_ids(self):
        payload = valid_summary()
        payload["calibration"]["cells"][1]["cell_id"] = "p2-d01-t1"
        with self.assertRaisesRegex(ValueError, "cell_id"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["cells"][1]["period_days"] = 2
        payload["calibration"]["cells"][1]["transit_depth_fraction"] = 0.001
        payload["calibration"]["cells"][1]["duration_hours"] = 1
        with self.assertRaisesRegex(ValueError, "signal cells must be unique"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["cells"][1]["trial_ids"][0] = "cal-a-0"
        with self.assertRaisesRegex(ValueError, "unique across all signal cells"):
            self.validate(payload)

    def test_rejects_invalid_counts_fractions_and_confidence_intervals(self):
        payload = valid_summary()
        payload["calibration"]["cells"][0]["n_recovered"] = 11
        with self.assertRaisesRegex(ValueError, "between zero"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["cells"][0]["recovery_fraction"] = 0.7
        with self.assertRaisesRegex(ValueError, "does not equal"):
            self.validate(payload)
        payload = valid_summary()
        payload["calibration"]["cells"][0]["confidence_interval"]["lower"] = 0.79
        with self.assertRaisesRegex(ValueError, "Wilson 95% method"):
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

    def test_rejects_timezone_naive_retrieval_timestamp(self):
        payload = valid_summary()
        payload["provenance"]["retrieved_at"] = "2026-12-21T00:00:00"
        with self.assertRaisesRegex(ValueError, "explicit timezone"):
            self.validate(payload)

    def test_rejects_non_string_identity_and_provenance_fields(self):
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
        with self.assertRaisesRegex(ValueError, "expected_target_id"):
            validate_tess_recovery_summary(
                valid_summary(),
                expected_target_id=123,
                expected_search_scope=EXPECTED_SCOPE,
            )

    def test_wilson_interval_is_ordered_and_bounded(self):
        for successes, trials in ((0, 10), (5, 10), (10, 10)):
            lower, upper = _wilson_interval(successes, trials)
            self.assertGreaterEqual(lower, 0.0)
            self.assertLessEqual(upper, 1.0)
            self.assertLessEqual(lower, upper)


if __name__ == "__main__":
    unittest.main()
