"""Offline integrity checks for the frozen TESS FP/EB matched-pair manifests."""

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TARGETS = ROOT / "data/manifests/tess_fp_eb_reference_cohort_v1_1.json"
REFERENCES = ROOT / "data/manifests/tess_fp_eb_matched_reference_targets_v1_1.json"
PRODUCTS = ROOT / "data/manifests/tess_fp_eb_matched_pair_products_v1_1.json"
LINKAGE = ROOT / "data/manifests/tess_fp_eb_exact_context_tce_linkage_v1_1.json"


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class TessFpEbMatchedPairManifestTests(unittest.TestCase):
    def test_four_target_and_three_reference_manifests_are_frozen(self):
        targets = _load(TARGETS)
        references = _load(REFERENCES)
        self.assertEqual(len(targets["targets"]), 4)
        self.assertEqual(len(references["targets"]), 3)
        self.assertEqual(
            targets["selection_protocol"]["status"],
            "partial_exact_context_identity_verified_two_of_four_targets; two_targets_unresolved; independent_review_pending",
        )
        self.assertEqual(
            references["selection_protocol"]["status"],
            "partial_exact_context_identity_verified_two_of_four_targets; two_targets_unresolved; independent_review_pending",
        )

    def test_product_manifest_records_ten_verified_products(self):
        products = _load(PRODUCTS)
        self.assertEqual(products["validation_status"], "passed")
        self.assertTrue(products["validation"]["valid"])
        self.assertEqual(products["validation"]["errors"], [])
        self.assertEqual(products["validation"]["products_verified"], 10)
        self.assertEqual(len(products["products"]), 10)
        seen = set()
        for product in products["products"]:
            key = (product["role"], product["target_id"], int(product["sector"]))
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertEqual(product["author"], "SPOC")
            self.assertEqual(product["data_rights"], "PUBLIC")
            self.assertEqual(float(product["exptime_seconds"]), 120.0)
            self.assertEqual(product["flux_field"], "PDCSAP_FLUX")
            self.assertTrue(product["fits_ticid_verified"])
            self.assertTrue(product["fits_sector_verified"])
            self.assertRegex(product["fits_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(product["raw_csv_sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(product["data_uri"].startswith("mast:TESS/product/"))

    def test_matched_pair_sector_intersections_are_product_backed(self):
        targets = _load(TARGETS)
        references = _load(REFERENCES)
        products = _load(PRODUCTS)
        product_keys = {
            (item["role"], item["target_id"], int(item["sector"]))
            for item in products["products"]
        }
        reference_ids = {item["target_id"] for item in references["targets"]}
        for target in targets["targets"]:
            match = target["selection_match"]
            reference_id = match["matched_reference_target_id"]
            self.assertIn(reference_id, reference_ids)
            self.assertLessEqual(
                float(match["absolute_magnitude_difference"]),
                float(match["magnitude_caliper"]),
            )
            shared = {int(value) for value in match["shared_sectors"]}
            target_sectors = {int(value) for value in target["sector_ids"]}
            reference = next(item for item in references["targets"] if item["target_id"] == reference_id)
            reference_sectors = {int(value) for value in reference["sector_ids"]}
            self.assertEqual(shared, target_sectors & reference_sectors)
            for sector in shared:
                self.assertIn(("fp_eb_target", target["target_id"], sector), product_keys)
                self.assertIn(("matched_reference", reference_id, sector), product_keys)

    def test_exact_context_tce_linkage_is_partial_and_scientifically_bounded(self):
        targets = _load(TARGETS)
        linkage = _load(LINKAGE)
        self.assertEqual(
            targets["selection_protocol"]["status"],
            "partial_exact_context_identity_verified_two_of_four_targets; two_targets_unresolved; independent_review_pending",
        )
        self.assertTrue(linkage["summary"]["identity_context_gate_passed"])
        self.assertEqual(linkage["summary"]["records_processed"], 2)
        self.assertEqual(linkage["summary"]["different_or_unverified_context_records_skipped"], 21)
        self.assertEqual(linkage["summary"]["precision_limited_only_measurement_links"], 2)
        self.assertEqual(linkage["summary"]["material_or_unresolved_measurement_conflict_links"], 0)
        self.assertFalse(linkage["summary"]["detector_evaluation_authorized"])
        self.assertEqual(
            {record["target_id"] for record in linkage["records"]},
            {"TIC 349786918", "TIC 233503636"},
        )
        for record in linkage["records"]:
            self.assertTrue(record["all_identity_checks_passed"])
            self.assertEqual(record["xml_planet_number"], record["tce_number"])
            self.assertEqual(record["linkage_audit_status"], "same_search_context_with_measurement_conflict")
            self.assertTrue(record["duration_comparison"]["precision_limited_only"])
            self.assertTrue(record["duration_comparison"]["same_at_csv_five_decimal_precision"])
            self.assertTrue(record["duration_comparison"]["within_three_reference_uncertainties"])

    def test_pc_reference_disposition_is_not_upgraded(self):
        references = _load(REFERENCES)
        target = next(item for item in references["targets"] if item["target_id"] == "TIC 198212955")
        source = target["source_refs"][0]
        self.assertEqual(source["tess_disposition"], "PC")
        self.assertEqual(source["tfopwg_disposition"], "PC")
        self.assertEqual(
            target["reference_status"],
            "source_reported_planet_candidate_reference_context",
        )


if __name__ == "__main__":
    unittest.main()
