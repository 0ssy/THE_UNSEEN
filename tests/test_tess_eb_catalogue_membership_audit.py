import tempfile
import unittest
from pathlib import Path

from unseen.tess_eb_catalogue_membership_audit import (
    build_membership_report,
    fetch_vizier_catalogue,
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
            path.write_text("tic_id,ra\n123,1\n456,2\n", encoding="utf-8")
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


    def test_vizier_retrieval_falls_back_to_documented_mirror(self):
        attempts = []

        class FakeTable:
            colnames = ["TIC", "signal_id"]

            def __len__(self):
                return 1

            def write(self, path, format, overwrite):
                Path(path).write_text(
                    "TIC,signal_id\\n123,1\\n",
                    encoding="utf-8",
                )

        class FakeClient:
            def __init__(self, mirror):
                self.mirror = mirror

            def get_catalogs(self, catalogue_id):
                if self.mirror == "vizier.cfa.harvard.edu":
                    raise OSError("simulated mirror outage")
                self.assert_catalogue = catalogue_id
                return [FakeTable()]

        def factory(**kwargs):
            attempts.append(kwargs["vizier_server"])
            return FakeClient(kwargs["vizier_server"])

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "catalogue.csv"
            metadata, path = fetch_vizier_catalogue(output, vizier_factory=factory)
            self.assertEqual(path, output)
            self.assertEqual(attempts, ["vizier.cfa.harvard.edu", "vizier.idia.ac.za"])
            self.assertEqual(metadata["vizier_server"], "vizier.idia.ac.za")
            self.assertEqual(metadata["returned_row_count"], 1)
            self.assertIn("123,1", output.read_text(encoding="utf-8"))

    def test_full_download_and_membership_flow_with_mocked_vizier_tap(self):
        def fake_catalogue_fetcher(output_path):
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                "tess_id,signal_id,period,epoch\n123,1,0.5,100.0\n",
                encoding="utf-8",
            )
            return (
                {
                    "source_type": "mock VizieR catalogue service",
                    "catalogue_id": "J/ApJS/258/16/tess-ebs",
                    "http_status": 200,
                    "content_type": "text/csv",
                },
                output_path,
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate = root / "frame.csv"
            candidate.write_text("tic_id,ra\n123,1\n456,2\n", encoding="utf-8")
            result = run_audit(
                candidate,
                root / "out",
                catalogue_fetcher=fake_catalogue_fetcher,
            )
            self.assertEqual(result["audit_status"], "completed")
            self.assertEqual(result["matched_candidate_count"], 1)
            self.assertEqual(result["targets"][0]["matched_signal_count"], 1)
            self.assertEqual(result["targets"][1]["membership_status"], "no_matching_entry_in_tess_ebs_v1_0")
            self.assertEqual(result["source"]["catalogue_id"], "J/ApJS/258/16/tess-ebs")


if __name__ == "__main__":
    unittest.main()
