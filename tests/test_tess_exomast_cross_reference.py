"""Tests for conservative Exo.MAST TCE archive cross-reference."""

import hashlib
import json
import unittest
from unittest.mock import patch

from unseen.tess_exomast_cross_reference import (
    _response_target_ids,
    _validate_inputs,
    query_exomast_tce_reference,
)


def _response(data, status=200):
    payload = json.dumps(data).encode("utf-8")
    return {
        "http_status": status,
        "response_sha256": hashlib.sha256(payload).hexdigest(),
        "response": data,
    }


class TessExomastCrossReferenceTests(unittest.TestCase):
    def test_validates_exact_tic_tce_and_sector(self):
        self.assertEqual(_validate_inputs("24265684", 1, "s0001-s0001"),
                         ("24265684", 1, "s0001-s0001"))
        for args in [
            ("TIC 24265684", 1, "s0001-s0001"),
            ("24265684", 0, "s0001-s0001"),
            ("24265684", 1, "1"),
            ("24265684", True, "s0001-s0001"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                _validate_inputs(*args)

    def test_extracts_target_ids_without_guessing(self):
        info = {
            "DV Data Header": {"TICID": 24265684},
            "DV Primary Header": {"OBJECT": "TIC 24265684"},
        }
        self.assertEqual(_response_target_ids(info), ["24265684"])
        self.assertEqual(_response_target_ids({"DV Primary Header": {"OBJECT": "unknown"}}), [])

    @patch("unseen.tess_exomast_cross_reference._request_json")
    def test_lists_exact_tce_and_verifies_metadata_target(self, request):
        request.side_effect = [
            _response({"TCE": ["s0001-s0001:TCE_1", "s0001-s0002:TCE_1"]}),
            _response({
                "DV Data Header": {"TICID": 24265684, "PERIOD": 9.02618},
                "DV Primary Header": {"OBJECT": "TIC 24265684"},
            }),
        ]
        result = query_exomast_tce_reference("24265684", 1, "s0001-s0001")
        self.assertEqual(result["archive_query_status"], "listed_metadata_retrieved")
        self.assertTrue(result["archive_target_identity_verified"])
        self.assertEqual(result["listing_query"]["matching_entry"], "s0001-s0001:TCE_1")
        self.assertEqual(result["returned_target_ids"], ["24265684"])
        self.assertEqual(result["tce_metadata"]["DV Data Header"]["PERIOD"], 9.02618)
        self.assertEqual(request.call_count, 2)

    @patch("unseen.tess_exomast_cross_reference._request_json")
    def test_does_not_query_metadata_when_exact_tce_is_not_listed(self, request):
        request.return_value = _response({"TCE": ["s0001-s0002:TCE_1"]})
        result = query_exomast_tce_reference("24265684", 1, "s0001-s0001")
        self.assertEqual(result["archive_query_status"], "exact_tce_not_listed")
        self.assertIsNone(result["tce_metadata"])
        self.assertEqual(request.call_count, 1)

    @patch("unseen.tess_exomast_cross_reference._request_json")
    def test_reports_service_unavailability_without_inventing_absence(self, request):
        request.side_effect = OSError("offline")
        result = query_exomast_tce_reference("24265684", 1, "s0001-s0001")
        self.assertEqual(result["archive_query_status"], "listing_unavailable_or_invalid")
        self.assertFalse(result["archive_target_identity_verified"])
        self.assertIn("offline", result["listing_query"]["error"])

    @patch("unseen.tess_exomast_cross_reference._request_json")
    def test_detects_returned_target_identity_mismatch(self, request):
        request.side_effect = [
            _response({"TCE": ["s0001-s0001:TCE_1"]}),
            _response({"DV Data Header": {"TICID": 12345678}}),
        ]
        result = query_exomast_tce_reference("24265684", 1, "s0001-s0001")
        self.assertEqual(result["archive_query_status"], "listed_metadata_identity_mismatch")
        self.assertFalse(result["archive_target_identity_verified"])
        self.assertEqual(result["returned_target_ids"], ["12345678"])

    @patch("unseen.tess_exomast_cross_reference._request_json")
    def test_reports_metadata_identity_unverified_when_headers_omit_target_id(self, request):
        request.side_effect = [
            _response({"TCE": ["s0001-s0001:TCE_1"]}),
            _response({"DV Primary Header": {"DATE_OBS": "2018-01-01"}}),
        ]
        result = query_exomast_tce_reference("24265684", 1, "s0001-s0001")
        self.assertEqual(result["archive_query_status"], "listed_metadata_identity_unverified")
        self.assertFalse(result["archive_target_identity_verified"])

    @patch("unseen.tess_exomast_cross_reference._request_json")
    def test_reports_metadata_failure_after_listing(self, request):
        request.side_effect = [
            _response({"TCE": ["s0001-s0001:TCE_1"]}),
            OSError("metadata endpoint unavailable"),
        ]
        result = query_exomast_tce_reference("24265684", 1, "s0001-s0001")
        self.assertEqual(result["archive_query_status"], "listed_metadata_unavailable")
        self.assertIsNone(result["tce_metadata"])


if __name__ == "__main__":
    unittest.main()
