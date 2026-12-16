import hashlib, json, tempfile, unittest
from pathlib import Path
from unseen.validate_tess_exomast_sector_manifest import validate_sector_manifest

class ValidateTessExoMastSectorManifestTests(unittest.TestCase):
    def _write(self, root):
        frame = root / "frame.csv"
        frame.write_text("tic_id,ra,dec\n123,1,2\n456,3,4\n", encoding="utf-8")
        frame_hash = hashlib.sha256(frame.read_bytes()).hexdigest()
        spoc_manifest = root / "spoc_manifest.json"
        spoc_manifest.write_text(json.dumps({
            "candidate_frame_csv_sha256": frame_hash,
            "targets": [{"target_id":"TIC 123","sector_ids":[1,2]},{"target_id":"TIC 456","sector_ids":[3]}]
        }), encoding="utf-8")
        spoc_hash = hashlib.sha256(spoc_manifest.read_bytes()).hexdigest()
        spoc_audit = root / "spoc_audit.json"
        spoc_audit.write_text(json.dumps({
            "audit_status":"completed",
            "provenance":{"candidate_frame_csv_sha256":frame_hash,"target_manifest_sha256":spoc_hash},
            "targets":[{"tic_id":"123","sector_ids":[1,2],"product_count":2},{"tic_id":"456","sector_ids":[3],"product_count":1}]
        }), encoding="utf-8")
        exo_manifest = root / "exo.json"
        exo_manifest.write_text(json.dumps({
            "selection_protocol":{"candidate_frame_csv_sha256":frame_hash,"spoc_target_manifest_sha256":spoc_hash},
            "targets":[{"target_id":"TIC 123","sector_ids":[1,2]},{"target_id":"TIC 456","sector_ids":[3]}]
        }), encoding="utf-8")
        return frame, spoc_manifest, spoc_audit, exo_manifest

    def test_accepts_exactly_pinned_target_and_sector_sets(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = validate_sector_manifest(*self._write(Path(tmp)))
            self.assertEqual(report["validation_status"], "passed")
            self.assertEqual(report["target_count"], 2)
            self.assertEqual(report["verified_sector_count"], 3)

    def test_rejects_sector_set_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = list(self._write(Path(tmp)))
            exo = json.loads(paths[3].read_text())
            exo["targets"][0]["sector_ids"] = [1]
            paths[3].write_text(json.dumps(exo), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sectors differ"):
                validate_sector_manifest(*paths)

    def test_rejects_spoc_audit_not_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = list(self._write(Path(tmp)))
            spoc = json.loads(paths[2].read_text())
            spoc["audit_status"] = "incomplete"
            paths[2].write_text(json.dumps(spoc), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must have completed"):
                validate_sector_manifest(*paths)

if __name__ == "__main__":
    unittest.main()
