import csv
import json
import tempfile
import unittest
from pathlib import Path

from unseen.build_tess_tic_sampling_frame import (
    SERVICE_COUNT,
    SERVICE_ROWS,
    build_sampling_frame,
    validate_query_plan,
)


def valid_plan():
    return {
        "schema_version": "1.0",
        "plan_id": "TESS-KD-MDWARF-PILOT-v1",
        "predeclared_at_utc": "2026-12-15T08:00:00Z",
        "selection_rationale": "Predeclared stellar-parameter stratum for archive-availability and evidence-quality assessment.",
        "selection_protocol": "Apply the supplied TIC Teff, logg, and Tmag bounds; do not inspect detector outputs before freezing this frame.",
        "columns": ["ID", "ra", "dec", "Tmag", "Teff", "logg", "rad"],
        "filters": [
            {"paramName": "Teff", "values": [{"min": 3000, "max": 4500}]},
            {"paramName": "logg", "values": [{"min": 4.0, "max": 5.2}]},
            {"paramName": "Tmag", "values": [{"min": 8, "max": 14}]},
        ],
        "max_results": 100,
    }


class FakeTable(list):
    def __init__(self, rows):
        super().__init__(rows)
        self.colnames = list(rows[0]) if rows else []


class TessTicSamplingFrameTests(unittest.TestCase):
    def test_query_plan_requires_explicit_filters_and_tic_column(self):
        plan = valid_plan()
        plan["filters"] = []
        self.assertTrue(any("filters" in error for error in validate_query_plan(plan)))
        plan = valid_plan()
        plan["columns"] = ["ra", "dec"]
        self.assertTrue(any("TIC identifier" in error for error in validate_query_plan(plan)))

    def test_rejects_naive_or_future_predeclaration_timestamps(self):
        plan = valid_plan()
        plan["predeclared_at_utc"] = "2026-12-15T08:00:00"
        self.assertTrue(any("UTC offset" in error for error in validate_query_plan(plan)))
        plan["predeclared_at_utc"] = "2999-01-01T00:00:00Z"
        self.assertTrue(any("future" in error for error in validate_query_plan(plan)))

    def test_rejects_query_exceeding_predeclared_cap_before_rows_download(self):
        calls = []

        def request(service, params):
            calls.append(service)
            return FakeTable([{"COUNT_BIG(*)": 101}])

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "exceeding the predeclared"):
                build_sampling_frame(valid_plan(), Path(directory), service_request=request)
        self.assertEqual(calls, [SERVICE_COUNT])

    def test_writes_hashed_frame_and_exact_query_provenance(self):
        rows = FakeTable([
            {"ID": 12345, "ra": 10.0, "dec": -20.0, "Tmag": 11.2, "Teff": 3700.0, "logg": 4.7, "rad": 0.5},
            {"ID": 67890, "ra": 11.0, "dec": -21.0, "Tmag": 12.1, "Teff": 3900.0, "logg": 4.8, "rad": 0.6},
        ])
        calls = []

        def request(service, params):
            calls.append((service, params))
            if service == SERVICE_COUNT:
                return FakeTable([{"COUNT_BIG(*)": 2}])
            return rows

        with tempfile.TemporaryDirectory() as directory:
            manifest = build_sampling_frame(valid_plan(), Path(directory), service_request=request)
            root = Path(directory)
            with (root / "tess_tic_sampling_frame.csv").open(encoding="utf-8", newline="") as handle:
                csv_rows = list(csv.DictReader(handle))
            saved_manifest = json.loads((root / "tess_tic_sampling_frame_manifest.json").read_text())
        self.assertEqual([call[0] for call in calls], [SERVICE_COUNT, SERVICE_ROWS])
        self.assertEqual(len(csv_rows), 2)
        self.assertEqual(csv_rows[0]["target_id"], "TIC 12345")
        self.assertEqual(manifest["matched_count"], 2)
        self.assertEqual(manifest["unique_tic_count"], 2)
        self.assertEqual(len(manifest["sampling_frame_csv_sha256"]), 64)
        self.assertEqual(saved_manifest["query"], {"columns": "ID,ra,dec,Tmag,Teff,logg,rad", "filters": valid_plan()["filters"]})

    def test_rejects_count_and_rows_service_mismatch(self):
        def request(service, params):
            if service == SERVICE_COUNT:
                return FakeTable([{"COUNT_BIG(*)": 2}])
            return FakeTable([{"ID": 12345}])

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "potentially truncated"):
                build_sampling_frame(valid_plan(), Path(directory), service_request=request)

    def test_refuses_to_overwrite_nonempty_output_directory_before_network_request(self):
        calls = []

        def request(service, params):
            calls.append(service)
            return FakeTable([{"COUNT_BIG(*)": 1}])

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "existing.txt").write_text("preserve", encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "not empty"):
                build_sampling_frame(valid_plan(), root, service_request=request)
            self.assertEqual((root / "existing.txt").read_text(encoding="utf-8"), "preserve")
        self.assertEqual(calls, [])

    def test_rejects_duplicate_tic_ids_from_archive(self):
        duplicate_rows = FakeTable([{"ID": 12345}, {"ID": 12345}])

        def request(service, params):
            return FakeTable([{"COUNT_BIG(*)": 2}]) if service == SERVICE_COUNT else duplicate_rows

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "duplicate TIC"):
                build_sampling_frame(valid_plan(), Path(directory), service_request=request)


if __name__ == "__main__":
    unittest.main()
