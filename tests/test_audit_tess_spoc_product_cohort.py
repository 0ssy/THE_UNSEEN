import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from unseen.audit_tess_spoc_product_cohort import validate_spoc_product_cohort


class TessSpocProductCohortAuditTests(unittest.TestCase):
    def _fixture(self, root: Path, *, available_count=1, downloaded_count=1):
        output = root / "run"
        (output / "fits").mkdir(parents=True)
        (output / "products" / "TIC_123").mkdir(parents=True)
        candidate_frame = root / "candidate.csv"
        candidate_frame.write_text("tic_id,ra,dec\n123,10,-20\n", encoding="utf-8")
        candidate_hash = hashlib.sha256(candidate_frame.read_bytes()).hexdigest()
        target_manifest = root / "targets.json"
        target_manifest.write_text(json.dumps({
            "schema_version": "1.0",
            "cohort_id": "TEST-COHORT",
            "candidate_frame_csv": candidate_frame.name,
            "candidate_frame_csv_sha256": candidate_hash,
            "targets": [{"target_id": "TIC 123", "selection_rationale": "test"}],
        }), encoding="utf-8")
        target_hash = hashlib.sha256(target_manifest.read_bytes()).hexdigest()
        observation_files = []
        for index in range(downloaded_count):
            product = f"tess-s0001-{index}.fits"
            fits_path = output / "fits" / product
            fits_path.write_bytes(f"fits-{index}".encode())
            csv_rel = f"products/TIC_123/{product}.csv"
            csv_path = output / csv_rel
            csv_path.write_text("time,flux,quality\n1,2,0\n", encoding="utf-8")
            observation_files.append({
                "path": csv_rel,
                "sector_id": "1",
                "mast_product_metadata": {
                    "product_filename": product,
                    "data_uri": f"mast:TESS/product/{product}",
                    "sequence_number": 1,
                    "author": "SPOC",
                    "data_rights": "PUBLIC",
                    "exptime_seconds": 120.0,
                    "fits_sha256": hashlib.sha256(fits_path.read_bytes()).hexdigest(),
                    "raw_csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                    "flux_semantics_verified": True,
                    "flux_field": "PDCSAP_FLUX",
                    "quality_column": "QUALITY",
                },
            })
        raw = {
            "schema_version": "1.0",
            "fetcher_version": "test-fetcher",
            "target_manifest_sha256": target_hash,
            "retrieval_started_at_utc": "2026-12-16T00:00:00+00:00",
            "retrieved_at_utc": "2026-12-16T00:01:00+00:00",
            "query_defaults": {"author": "SPOC", "exptime_seconds": 120.0},
            "observations": [{
                "target_id": "TIC 123",
                "selection_counts": {
                    "available_public_exposure_product_count": available_count,
                    "available_public_exposure_sector_ids": [1],
                },
                "source_files": observation_files,
            }],
            "unavailable_targets": [],
            "download_errors": [],
        }
        raw_path = output / "raw_cohort_manifest.json"
        raw_path.write_text(json.dumps(raw), encoding="utf-8")
        return raw_path, target_manifest, output, candidate_frame

    def test_verifies_public_products_and_exact_file_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, targets, output, candidate = self._fixture(Path(tmp))
            report = validate_spoc_product_cohort(raw, targets, output, candidate)
            self.assertEqual(report["audit_status"], "completed")
            self.assertEqual(report["summary"]["targets_with_verified_public_products"], 1)
            self.assertEqual(report["summary"]["downloaded_product_count"], 1)
            self.assertEqual(report["targets"][0]["sector_ids"], ["1"])

    def test_flags_product_cap_truncation_as_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, targets, output, candidate = self._fixture(Path(tmp), available_count=2, downloaded_count=1)
            report = validate_spoc_product_cohort(raw, targets, output, candidate)
            self.assertEqual(report["audit_status"], "incomplete")
            self.assertFalse(report["targets"][0]["product_inventory_complete"])
            self.assertEqual(report["summary"]["truncated_target_count"], 1)

    def test_unavailable_target_is_archive_state_not_scientific_absence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "run"
            output.mkdir()
            targets = root / "targets.json"
            candidate = root / "candidate.csv"
            candidate.write_text("tic_id,ra,dec\n123,10,-20\n", encoding="utf-8")
            candidate_hash = hashlib.sha256(candidate.read_bytes()).hexdigest()
            targets.write_text(json.dumps({
                "schema_version": "1.0",
                "cohort_id": "TEST-COHORT",
                "candidate_frame_csv": candidate.name,
                "candidate_frame_csv_sha256": candidate_hash,
                "targets": [{"target_id": "TIC 123", "selection_rationale": "test"}],
            }), encoding="utf-8")
            target_hash = hashlib.sha256(targets.read_bytes()).hexdigest()
            raw = {
                "schema_version": "1.0",
                "target_manifest_sha256": target_hash,
                "observations": [],
                "unavailable_targets": [{"target_id": "TIC 123", "status": "no_matching_public_products"}],
                "download_errors": [],
            }
            raw_path = output / "raw_cohort_manifest.json"
            raw_path.write_text(json.dumps(raw), encoding="utf-8")
            report = validate_spoc_product_cohort(raw_path, targets, output, candidate)
            self.assertEqual(report["audit_status"], "completed_with_unavailable_targets")
            self.assertEqual(report["targets"][0]["status"], "no_matching_public_products")
            self.assertIn("not a non-detection", report["targets"][0]["permitted_interpretation"])

    def test_rejects_target_manifest_byte_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, targets, output, candidate = self._fixture(Path(tmp))
            targets.write_text(targets.read_text(encoding="utf-8") + " ", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exact target-manifest bytes"):
                validate_spoc_product_cohort(raw, targets, output, candidate)


if __name__ == "__main__":
    unittest.main()
