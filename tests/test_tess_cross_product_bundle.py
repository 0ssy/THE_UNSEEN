"""Tests for conservative target-level TESS product evidence bundling."""

import json
import tempfile
import unittest
from pathlib import Path

from unseen.tess_cross_product_bundle import (
    build_tess_cross_product_bundle,
    build_tess_cross_product_bundle_from_files,
)


def _card(target="TIC 123456789", investigation="investigation-1", instrument="SPOC"):
    return {
        "evidence_case": {
            "investigation_id": investigation,
            "target_id": target,
            "mission": "TESS",
            "instrument": instrument,
            "observation": {
                "observed_fraction": None,
                "relative_sensitivity": None,
                "noise_level": None,
                "event_coverage": None,
                "cadence_days": None,
                "largest_gap_days": None,
            },
            "signal": {
                "candidate_present": True,
                "independent_validation": False,
                "period_days": 2.5,
            },
            "provenance": {
                "source_product_type": "test product",
                "source_sha256": "a" * 64,
            },
        },
        "assessment": {
            "signal_status": "signal_detected",
            "observation_quality": "not_assessed",
            "confidence": "candidate_reported_upstream",
        },
        "adapter": {"version": "test"},
    }


class TessCrossProductBundleTests(unittest.TestCase):
    def test_bundles_same_target_without_claiming_same_candidate(self):
        csv_card = _card(investigation="TESS-TCECSV-123456789-1")
        xml_card = _card(investigation="TESS-DVR-123456789-PN2-TASK117")
        result = build_tess_cross_product_bundle(csv_card, xml_card)

        self.assertEqual(result["target"]["target_id"], "TIC 123456789")
        self.assertEqual(result["bundle_scope"], "same_target_separate_candidate_products")
        self.assertEqual(
            result["product_identity"]["candidate_correspondence"],
            "not_established",
        )
        self.assertEqual(
            result["product_identity"]["csv_investigation_id"],
            "TESS-TCECSV-123456789-1",
        )
        self.assertEqual(
            result["product_identity"]["xml_investigation_id"],
            "TESS-DVR-123456789-PN2-TASK117",
        )
        self.assertIsNone(
            result["product_cards"]["tce_statistics_csv"]["evidence_case"]
            ["observation"]["event_coverage"]
        )
        self.assertFalse(
            result["product_cards"]["data_validation_xml"]["evidence_case"]
            ["signal"]["independent_validation"]
        )

    def test_rejects_different_targets(self):
        with self.assertRaisesRegex(ValueError, "target identifiers differ"):
            build_tess_cross_product_bundle(
                _card(target="TIC 123456789"),
                _card(target="TIC 987654321"),
            )

    def test_rejects_non_tess_or_non_spoc_cards(self):
        card = _card(instrument="OTHER")
        with self.assertRaisesRegex(ValueError, "instrument"):
            build_tess_cross_product_bundle(_card(), card)

    def test_rejects_cards_that_claim_independent_validation(self):
        card = _card()
        card["evidence_case"]["signal"]["independent_validation"] = True
        with self.assertRaisesRegex(ValueError, "independent_validation=false"):
            build_tess_cross_product_bundle(card, _card())

    def test_rejects_missing_candidate_assessment(self):
        card = _card()
        card["assessment"]["signal_status"] = "not_detected"
        with self.assertRaisesRegex(ValueError, "upstream TCE detection"):
            build_tess_cross_product_bundle(card, _card())

    def test_file_workflow_writes_a_json_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "csv.json"
            xml_path = root / "xml.json"
            csv_path.write_text(json.dumps(_card()), encoding="utf-8")
            xml_path.write_text(
                json.dumps(_card(investigation="xml-investigation")),
                encoding="utf-8",
            )
            bundle = build_tess_cross_product_bundle_from_files(csv_path, xml_path)
            self.assertEqual(bundle["target"]["target_id"], "TIC 123456789")

    def test_rejects_non_json_numeric_values(self):
        card = _card()
        card["evidence_case"]["provenance"]["invalid"] = float("nan")
        with self.assertRaisesRegex(ValueError, "strict JSON"):
            build_tess_cross_product_bundle(card, _card())


if __name__ == "__main__":
    unittest.main()
