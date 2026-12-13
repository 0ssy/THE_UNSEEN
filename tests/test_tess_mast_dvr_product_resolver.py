"""Tests for exact TESS DV XML product resolution against MAST rows."""

import unittest

from unseen.tess_mast_dvr_product_resolver import select_exact_dvr_product


class FakeTable(list):
    colnames = [
        "obs_id", "obs_collection", "dataURI", "productFilename",
        "productType", "productGroupDescription", "productSubGroupDescription",
        "description", "size", "dataRights",
    ]


def _row(filename, uri=None):
    return {
        "obs_id": "tess2020-0001",
        "obs_collection": "TESS",
        "dataURI": uri or f"mast:TESS/product/{filename}",
        "productFilename": filename,
        "productType": "SCIENCE",
        "productGroupDescription": "DVR",
        "productSubGroupDescription": "XML",
        "description": "Data Validation Results",
        "size": 123456,
        "dataRights": "PUBLIC",
    }


class TessMastDvrProductResolverTests(unittest.TestCase):
    def setUp(self):
        self.expected = "tess20182062045859-s0001-s0001-0000000024265684-00366_dvr.xml.gz"

    def test_selects_only_exact_filename_from_manifest(self):
        products = FakeTable([
            _row("different_target_dvr.xml.gz"),
            _row(self.expected),
            _row("another_sector_dvr.xml.gz"),
        ])
        result = select_exact_dvr_product(products, self.expected)
        self.assertEqual(result["status"], "exact_product_resolved")
        self.assertEqual(result["matching_product_count"], 1)
        self.assertEqual(result["product"]["dataURI"], f"mast:TESS/product/{self.expected}")

    def test_reports_missing_exact_product_without_fallback(self):
        result = select_exact_dvr_product(
            FakeTable([_row("similar_but_not_exact_dvr.xml.gz")]),
            self.expected,
        )
        self.assertEqual(result["status"], "exact_product_not_found")
        self.assertIsNone(result["product"])

    def test_rejects_invalid_or_mismatched_data_uri(self):
        products = FakeTable([_row(self.expected, "mast:TESS/product/other.xml.gz")])
        with self.assertRaisesRegex(ValueError, "does not match"):
            select_exact_dvr_product(products, self.expected)

    def test_rejects_non_mast_product_uri(self):
        products = FakeTable([_row(self.expected, "https://archive.stsci.edu/product.xml.gz")])
        with self.assertRaisesRegex(ValueError, "valid mast:TESS/product"):
            select_exact_dvr_product(products, self.expected)

    def test_rejects_multiple_distinct_exact_product_uris(self):
        second = _row(self.expected, f"mast:TESS/product/{self.expected}?version=2")
        products = FakeTable([
            _row(self.expected),
            second,
        ])
        with self.assertRaisesRegex(ValueError, "distinct MAST dataURIs"):
            select_exact_dvr_product(products, self.expected)

    def test_deduplicates_repeated_rows_with_same_exact_data_uri(self):
        products = FakeTable([_row(self.expected), _row(self.expected)])
        result = select_exact_dvr_product(products, self.expected)
        self.assertEqual(result["status"], "exact_product_resolved")
        self.assertEqual(result["matching_product_count"], 2)


if __name__ == "__main__":
    unittest.main()
