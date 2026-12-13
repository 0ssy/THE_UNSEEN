"""Integrity checks for the expanded 11-target real-light-curve pilot manifest."""

import json
import unittest
from pathlib import Path


MANIFEST = Path(__file__).resolve().parents[1] / "data" / "manifests" / "tess_expanded_11_target_injection_pilot.example.json"
ADDED_SECTORS = {
    "TIC 257605131": [4, 5],
    "TIC 55650590": [1, 27],
    "TIC 259962054": [1, 2],
    "TIC 220479565": [3, 4],
    "TIC 420112589": [14, 40],
    "TIC 198212955": [14, 40],
}


class ExpandedTessInjectionManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_has_eleven_unique_targets(self):
        targets = self.manifest["targets"]
        ids = [target["target_id"] for target in targets]
        self.assertEqual(len(ids), 11)
        self.assertEqual(len(set(ids)), 11)

    def test_all_six_additional_targets_have_explicit_sector_selection(self):
        targets = {target["target_id"]: target for target in self.manifest["targets"]}
        for target_id, sectors in ADDED_SECTORS.items():
            with self.subTest(target_id=target_id):
                self.assertEqual(targets[target_id]["sector_ids"], sectors)

    def test_reference_metadata_is_provenance_not_detector_input(self):
        targets = {target["target_id"]: target for target in self.manifest["targets"]}
        for target_id in ADDED_SECTORS:
            with self.subTest(target_id=target_id):
                metadata = targets[target_id]["selection_metadata"]
                self.assertEqual(metadata["use_in_detector"], "not_provided")
                self.assertTrue(metadata["reference_sources"])
                self.assertTrue(all(url.startswith("https://") for url in metadata["reference_sources"]))

    def test_protocol_does_not_claim_negative_controls_or_population_representativeness(self):
        protocol = self.manifest["selection_protocol"]
        text = " ".join(protocol["cautions"]).lower()
        self.assertIn("not random or representative", protocol["selection_method"].lower())
        self.assertIn("does not create signal-free negative controls", text)
        self.assertIn("not a natural-population completeness estimate", text)


if __name__ == "__main__":
    unittest.main()
