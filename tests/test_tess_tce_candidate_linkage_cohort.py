"""Offline tests for exact-context TCE CSV/DV XML cohort linkage."""

import tempfile
import unittest
from pathlib import Path

from unseen.tess_tce_candidate_linkage_cohort import (
    _exomast_linkage_payload,
    _download_tce_csv,
    select_exact_context_records,
    summarize_measurement_precision,
)


class TessTceCandidateLinkageCohortTests(unittest.TestCase):
    def test_only_exact_dvt_context_records_are_selected(self):
        audit = {
            "targets": [
                {
                    "target_id": "TIC 123",
                    "tce_records": [
                        {
                            "listing_entry": "s0001-s0013:TCE_1",
                            "dvt_observation_context": {
                                "status": "same_search_context_file_match",
                                "observation_id": "tess123-s0001-s0013-0000000000000123-00001",
                            },
                        },
                        {
                            "listing_entry": "s0001-s0013:TCE_2",
                            "dvt_observation_context": {
                                "status": "different_search_or_sector_context",
                            },
                        },
                    ],
                }
            ]
        }
        exact, skipped = select_exact_context_records(audit)
        self.assertEqual(len(exact), 1)
        self.assertEqual(exact[0][1]["listing_entry"], "s0001-s0013:TCE_1")
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["reason"], "different_search_or_sector_context")
        self.assertIn("Not linked or evaluated", skipped[0]["interpretation"])

    def test_exomast_payload_preserves_identity_headers(self):
        record = {
            "metadata_status": "retrieved_target_verified",
            "target_identity_verified": True,
            "tce_linkage_metadata": {
                "request": {
                    "tic_id": "123",
                    "tce_number": 1,
                    "sector_range": "s0001-s0013",
                    "expected_listing_entry": "s0001-s0013:TCE_1",
                },
                "listing_query": {"matching_entry": "s0001-s0013:TCE_1"},
                "tce_metadata": {
                    "DV Data Header": {"TICID": "123", "TESSDatetime": "tess123"},
                    "DV Primary Header": {"RESFILE": "target_dvt.fits.gz"},
                },
            },
        }
        payload = _exomast_linkage_payload(record)
        self.assertEqual(payload["archive_query_status"], "listed_metadata_retrieved")
        self.assertTrue(payload["archive_target_identity_verified"])
        self.assertEqual(payload["request"]["tce_number"], 1)
        self.assertEqual(payload["tce_metadata"]["DV Data Header"]["TICID"], "123")

    def test_precision_limited_discrepancy_is_reported_without_relaxing_status(self):
        result = summarize_measurement_precision({
            "fit_measurement_comparisons_csv_vs_xml_all_transits_fit": {
                "duration_hours": {
                    "left": 2.07562,
                    "right": 2.075616701663651,
                    "absolute_difference": 3.298336349e-6,
                    "tolerance": 1e-6,
                    "matches": False,
                    "left_precision_diagnostic": {
                        "rounds_to_same_decimal_value": True,
                    },
                    "within_3_reference_uncertainties": True,
                }
            },
            "candidate_metric_comparisons_csv_vs_xml_tps_candidate": {},
            "measurement_comparisons_csv_vs_exomast_dv_header": {
                "duration_hours": {
                    "left": 2.07562,
                    "right": 2.075616701663651,
                    "absolute_difference": 3.298336349e-6,
                    "tolerance": 1e-6,
                    "matches": False,
                    "left_precision_diagnostic": {
                        "rounds_to_same_decimal_value": True,
                    },
                }
            },
        })
        self.assertEqual(result["strict_mismatch_count"], 2)
        self.assertTrue(result["all_strict_mismatches_are_precision_limited"])
        self.assertEqual(result["material_or_unresolved_mismatch_fields"], [])
        self.assertEqual(len(result["precision_limited_mismatch_fields"]), 2)
        self.assertEqual(result["strict_mismatches"][0]["strict_tolerance"], 1e-6)

    def test_material_measurement_difference_is_not_precision_limited(self):
        result = summarize_measurement_precision({
            "fit_measurement_comparisons_csv_vs_xml_all_transits_fit": {
                "depth_ppm": {
                    "left": 100.0,
                    "right": 250.0,
                    "absolute_difference": 150.0,
                    "tolerance": 0.1,
                    "matches": False,
                    "left_precision_diagnostic": {
                        "rounds_to_same_decimal_value": False,
                    },
                    "within_3_reference_uncertainties": False,
                }
            }
        })
        self.assertFalse(result["all_strict_mismatches_are_precision_limited"])
        self.assertEqual(len(result["material_or_unresolved_mismatch_fields"]), 1)

    def test_download_rejects_non_archive_hosts(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "tce.csv"
            with self.assertRaises(ValueError):
                _download_tce_csv(
                    "https://example.com/missions/tess/catalogs/tce/tce.csv",
                    "tce.csv",
                    output,
                )

    def test_download_rejects_filename_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "wrong.csv"
            with self.assertRaises(ValueError):
                _download_tce_csv(
                    "https://archive.stsci.edu/missions/tess/catalogs/tce/right.csv",
                    "wrong.csv",
                    output,
                )


if __name__ == "__main__":
    unittest.main()
