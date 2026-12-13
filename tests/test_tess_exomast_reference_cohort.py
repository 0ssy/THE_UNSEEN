"""Tests for metadata-only Exo.MAST TCE cohort audit parsing."""

import unittest
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from unseen.tess_exomast_reference_cohort import (
    parse_tce_listing_entry,
    sector_range_overlaps,
    _tic_digits,
    _head_tce_csv_archive_product,
    assess_dvt_observation_context,
)


class TessExomastReferenceCohortTests(unittest.TestCase):
    def test_parses_exact_tce_listing_entry(self):
        self.assertEqual(
            parse_tce_listing_entry("s0001-s0002:TCE_17"),
            ("s0001-s0002", 17),
        )

    def test_rejects_malformed_tce_listing_entry(self):
        for value in ["s1-s2:TCE_1", "s0001-s0002:TCE_X", "TCE_1", "s0001-s0002:TCE_0"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_tce_listing_entry(value)

    def test_sector_overlap_includes_single_and_multi_sector_ranges(self):
        self.assertTrue(sector_range_overlaps("s0001-s0001", [1, 2]))
        self.assertTrue(sector_range_overlaps("s0001-s0003", [2]))
        self.assertTrue(sector_range_overlaps("s0016-s0056", [16, 56]))
        self.assertFalse(sector_range_overlaps("s0003-s0004", [1, 2]))
        self.assertFalse(sector_range_overlaps("invalid", [1]))

    def test_catalogue_csv_probe_uses_head_and_records_metadata_only(self):
        class FakeResponse:
            status = 200
            headers = {
                "Content-Length": "123456",
                "Last-Modified": "Wed, 12 May 2021 14:11:43 GMT",
                "ETag": '"sample-etag"',
                "Content-Type": "text/csv",
            }

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch(
            "unseen.tess_exomast_reference_cohort.urlopen",
            return_value=FakeResponse(),
        ) as mocked:
            result = _head_tce_csv_archive_product(
                "tess2018206190142", "s0001-s0001", 5.0
            )

        request = mocked.call_args.args[0]
        self.assertEqual(request.get_method(), "HEAD")
        self.assertEqual(
            result["url"],
            "https://archive.stsci.edu/missions/tess/catalogs/tce/"
            "tess2018206190142-s0001-s0001_dvr-tcestats.csv",
        )
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["content_length"], "123456")
        self.assertFalse(result["response_body_downloaded"])

    def test_catalogue_csv_probe_does_not_treat_404_as_physical_absence(self):
        url = (
            "https://archive.stsci.edu/missions/tess/catalogs/tce/"
            "tess2018206190142-s0001-s0001_dvr-tcestats.csv"
        )
        error = HTTPError(url, 404, "Not Found", {}, None)
        with patch(
            "unseen.tess_exomast_reference_cohort.urlopen",
            side_effect=error,
        ):
            result = _head_tce_csv_archive_product(
                "tess2018206190142", "s0001-s0001", 5.0
            )
        self.assertEqual(result["status"], "not_found_at_query_time")
        self.assertFalse(result["response_body_downloaded"])
        self.assertIn("not evidence of physical absence", result["interpretation"])

    def test_catalogue_csv_probe_treats_network_failure_as_unverified(self):
        with patch(
            "unseen.tess_exomast_reference_cohort.urlopen",
            side_effect=URLError("temporary failure"),
        ):
            result = _head_tce_csv_archive_product(
                "tess2018206190142", "s0001-s0001", 5.0
            )
        self.assertEqual(result["status"], "request_unavailable_or_unverified")
        self.assertFalse(result["response_body_downloaded"])

    def test_catalogue_csv_probe_rejects_invalid_search_or_sector_metadata(self):
        self.assertEqual(
            _head_tce_csv_archive_product("not-a-search-id", "s0001-s0001", 5.0)["status"],
            "invalid_search_identifier",
        )
        self.assertEqual(
            _head_tce_csv_archive_product("tess2018206190142", "sector-1", 5.0)["status"],
            "invalid_sector_range",
        )

    def test_dvt_filename_context_matches_exact_requested_search_and_sector(self):
        result = assess_dvt_observation_context(
            "/archive/tess2018206190142-s0001-s0001-0000000024265684-00366_dvt.fits",
            "24265684",
            "s0001-s0001",
            "tess2018206190142",
        )
        self.assertEqual(result["status"], "same_search_context_file_match")
        self.assertTrue(result["matches_target"])
        self.assertTrue(result["matches_search_identifier"])
        self.assertTrue(result["matches_sector_range"])
        self.assertFalse(result["tce_number_verified_from_filename"])

    def test_dvt_filename_context_flags_search_identifier_mismatch(self):
        result = assess_dvt_observation_context(
            "tess2023018070040-s0001-s0001-0000000024265684-00366_dvt.fits",
            "24265684",
            "s0001-s0001",
            "tess2018206190142",
        )
        self.assertEqual(result["status"], "different_search_context")
        self.assertEqual(result["mismatches"], ["search_identifier_mismatch"])

    def test_dvt_filename_context_flags_sector_range_mismatch(self):
        result = assess_dvt_observation_context(
            "tess2018206190142-s0061-s0061-0000000024265684-00366_dvt.fits",
            "24265684",
            "s0001-s0001",
            "tess2018206190142",
        )
        self.assertEqual(result["status"], "different_search_context")
        self.assertEqual(result["mismatches"], ["sector_range_mismatch"])

    def test_dvt_filename_context_flags_target_mismatch(self):
        result = assess_dvt_observation_context(
            "tess2018206190142-s0001-s0001-0000000024265684-00366_dvt.fits",
            "307210830",
            "s0001-s0001",
            "tess2018206190142",
        )
        self.assertEqual(result["status"], "different_search_context")
        self.assertEqual(result["mismatches"], ["target_identifier_mismatch"])

    def test_dvt_filename_context_rejects_unparseable_or_missing_names(self):
        self.assertEqual(
            assess_dvt_observation_context("bad_dvt.fits", "24265684", "s0001-s0001", "tess2018206190142")["status"],
            "unparseable_dvt_observation_id",
        )
        self.assertEqual(
            assess_dvt_observation_context(None, "24265684", "s0001-s0001", "tess2018206190142")["status"],
            "missing_dvt_observation_id",
        )

    def test_requires_exact_tic_target_identifier(self):
        self.assertEqual(_tic_digits("TIC 24265684"), "24265684")
        with self.assertRaises(ValueError):
            _tic_digits("24265684")
        with self.assertRaises(ValueError):
            _tic_digits("TIC 24A65684")


if __name__ == "__main__":
    unittest.main()
