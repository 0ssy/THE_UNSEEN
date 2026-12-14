"""Tests for exact TESS DV XML product resolution against MAST rows."""

import unittest

from unseen.tess_mast_dvr_product_resolver import (
    classify_dv_resfile,
    select_dvr_product_for_obs_id,
    select_exact_dvr_product,
)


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

    def test_classifies_resfile_product_type_before_xml_comparison(self):
        self.assertEqual(classify_dv_resfile("target_dvt.fits.gz"), "dvt_fits")
        self.assertEqual(classify_dv_resfile("target_dvt.fits"), "dvt_fits")
        self.assertEqual(classify_dv_resfile("target_dvr.xml.gz"), "dvr_xml")
        self.assertEqual(classify_dv_resfile("target_dvr.xml"), "dvr_xml")
        self.assertEqual(classify_dv_resfile(None), "missing")
        self.assertEqual(classify_dv_resfile("other_product.fits"), "unknown")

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
        products = FakeTable([
            _row(self.expected),
            _row(self.expected, f"mast:TESS/product/alternate/{self.expected}"),
        ])
        with self.assertRaisesRegex(ValueError, "distinct MAST dataURIs"):
            select_exact_dvr_product(products, self.expected)

    def test_deduplicates_repeated_rows_with_same_exact_data_uri(self):
        products = FakeTable([_row(self.expected), _row(self.expected)])
        result = select_exact_dvr_product(products, self.expected)
        self.assertEqual(result["status"], "exact_product_resolved")
        self.assertEqual(result["matching_product_count"], 2)

    def test_resolves_manifest_dvr_xml_from_exact_dvt_observation_id(self):
        obs_id = "tess2018206190142-s0001-s0001-0000000024265684-00366"
        dvr_filename = f"{obs_id}_dvr.xml"
        products = FakeTable([
            _row(f"{obs_id}_dvt.fits"),
            _row(f"{obs_id}_dvr.pdf"),
            _row(dvr_filename),
        ])
        result = select_dvr_product_for_obs_id(
            products,
            obs_id,
            preferred_filename=self.expected,
        )
        self.assertEqual(result["status"], "product_resolved_by_obs_id")
        self.assertEqual(result["product"]["productFilename"], dvr_filename)
        self.assertFalse(result["preferred_filename_matches"])
        self.assertEqual(result["product"]["dataURI"], f"mast:TESS/product/{dvr_filename}")

    def test_does_not_choose_between_xml_and_gzip_variants(self):
        obs_id = "tess2018206190142-s0001-s0001-0000000024265684-00366"
        products = FakeTable([
            _row(f"{obs_id}_dvr.xml"),
            _row(f"{obs_id}_dvr.xml.gz"),
        ])
        with self.assertRaisesRegex(ValueError, "distinct DVR XML dataURIs"):
            select_dvr_product_for_obs_id(products, obs_id)

    def test_reports_missing_dvr_xml_for_exact_observation_id(self):
        obs_id = "tess2018206190142-s0001-s0001-0000000024265684-00366"
        products = FakeTable([_row(f"{obs_id}_dvt.fits")])
        result = select_dvr_product_for_obs_id(products, obs_id)
        self.assertEqual(result["status"], "dvr_product_not_found_for_obs_id")
        self.assertIsNone(result["product"])


if __name__ == "__main__":
    unittest.main()
