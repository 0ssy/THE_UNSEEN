import tempfile
import unittest
from pathlib import Path

from unseen.tess_eb_catalogue_membership_audit import (
    build_membership_report,
    normalize_tic,
    read_candidate_tics,
    run_audit,
)


class TestTessEBCatalogueMembershipAudit(unittest.TestCase):
    def test_normalize_tic_prefix_and_leading_zeroes(self):
        self.assertEqual(normalize_tic(" TIC 000123 "), "123")
        self.assertEqual(normalize_tic("123.0"), "123")

    def test_reads_tic_ids_from_tic_id_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.csv"
            path.write_text("tic_id,ra\\n123,1\\n456,2\\n", encoding="utf-8")
            self.assertEqual(read_candidate_tics(path), ["123", "456"])

    def test_rejects_invalid_tic(self):
        with self.assertRaises(ValueError):
            normalize_tic("TOI 123")

    def test_candidate_frame_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.csv"
            path.write_text("tic_id,ra\n123,1\nTIC 123,2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_candidate_tics(path)

    def test_multiple_eb_signals_are_preserved_and_nonmatch_is_scoped(self):
        report = build_membership_report(
            candidate_tics=["123", "456"],
            catalogue_rows=[
                {"tic_id": "123", "record": {"tess_id": "123", "signal_id": "1", "period": "0.5"}},
                {"tic_id": "123", "record": {"tess_id": "123", "signal_id": "2", "period": "1.0"}},
            ],
            source_metadata={"product_filename": "hlsp_tess-ebs_v1.0_cat.csv", "data_uri": "mast:HLSP/catalog.csv"},
            candidate_frame_sha256="a" * 64,
            catalogue_sha256="b" * 64,
            retrieved_at_utc="2026-12-16T00:00:00+00:00",
        )
        self.assertEqual(report["targets"][0]["membership_status"], "matched_in_tess_ebs_v1_0")
        self.assertEqual(report["targets"][0]["matched_signal_count"], 2)
        self.assertEqual(report["targets"][1]["membership_status"], "no_matching_entry_in_tess_ebs_v1_0")
        self.assertIn("does not establish", report["targets"][1]["permitted_interpretation"])
        self.assertEqual(report["source"]["catalogue_scope"]["sectors"], [1, 26])
        self.assertEqual(report["catalogue_row_count"], 2)


    def test_full_download_and_membership_flow_with_mocked_mast(self):
        class FakeObservations:
            @staticmethod
            def query_criteria(**criteria):
                return [{
                    "obs_collection": "HLSP",
                    "obs_id": "TESS-EBs",
                    "provenance_name": "tess-ebs",
                }]

            @staticmethod
            def get_product_list(observations):
                return [{
                    "productFilename": "hlsp_tess-ebs_tess_lcf-ffi_s0001-s0026_tess_v1.0_cat.csv",
                    "dataURI": "mast:HLSP/tess-ebs/catalog.csv",
                    "dataRights": "PUBLIC",
                    "productType": "CATALOG",
                    "obs_collection": "HLSP",
                    "project": "TESS",
                    "size": 123,
                }]

            @staticmethod
            def download_file(data_uri, local_path):
                Path(local_path).write_text(
                    "tess_id,signal_id,period,epoch\n123,1,0.5,100.0\n",
                    encoding="utf-8",
                )
                return ("COMPLETE", None, None)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate = root / "frame.csv"
            candidate.write_text("tic_id,ra\n123,1\n456,2\n", encoding="utf-8")
            result = run_audit(candidate, root / "out", observations_client=FakeObservations)
            self.assertEqual(result["audit_status"], "completed")
            self.assertEqual(result["matched_candidate_count"], 1)
            self.assertEqual(result["targets"][0]["matched_signal_count"], 1)
            self.assertEqual(result["targets"][1]["membership_status"], "no_matching_entry_in_tess_ebs_v1_0")
            self.assertEqual(result["source"]["observation_metadata"]["provenance_name"], "tess-ebs")


if __name__ == "__main__":
    unittest.main()
