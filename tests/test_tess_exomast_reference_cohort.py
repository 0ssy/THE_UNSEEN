"""Tests for metadata-only Exo.MAST TCE cohort audit parsing."""

import unittest

from unseen.tess_exomast_reference_cohort import (
    parse_tce_listing_entry,
    sector_range_overlaps,
    _tic_digits,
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

    def test_requires_exact_tic_target_identifier(self):
        self.assertEqual(_tic_digits("TIC 24265684"), "24265684")
        with self.assertRaises(ValueError):
            _tic_digits("24265684")
        with self.assertRaises(ValueError):
            _tic_digits("TIC 24A65684")


if __name__ == "__main__":
    unittest.main()
