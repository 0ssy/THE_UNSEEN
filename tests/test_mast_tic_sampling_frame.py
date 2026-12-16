import csv
import json
import tempfile
import unittest
from pathlib import Path

from unseen.mast_tic_sampling_frame import (
    _extract_count,
    _extract_rows,
    run,
    validate_filters,
)


class MastTicSamplingFrameTests(unittest.TestCase):
    def test_validates_researcher_supplied_filters(self):
        self.assertEqual(
            validate_filters([{"paramName": "Tmag", "values": [{"min": 8, "max": 10}]}])[0]["paramName"],
            "Tmag",
        )
        with self.assertRaises(ValueError):
            validate_filters([])
        with self.assertRaises(ValueError):
            validate_filters([{"paramName": "Tmag", "values": []}])
        self.assertEqual(
            validate_filters([{"paramName": "TIC ID", "freeText": "%201234%"}])[0]["values"],
            [],
        )

    def test_extracts_count_and_rows(self):
        self.assertEqual(_extract_count({"status": "COMPLETE", "data": [{"COUNT_BIG(*)": 42}]}), 42)
        self.assertEqual(_extract_rows({"status": "COMPLETE", "data": [{"ID": 123}]}), [{"ID": 123}])
        with self.assertRaises(ValueError):
            _extract_count({"status": "COMPLETE", "data": [{"wrong": 42}]})

    def test_count_first_paged_retrieval_and_provenance(self):
        filters = [{"paramName": "Tmag", "values": [{"min": 8, "max": 10}]}]
        calls = []

        def fake_query(request, timeout):
            calls.append(request)
            if request["service"] == "Mast.Catalogs.Filtered.Tic":
                payload = {"status": "COMPLETE", "data": [{"COUNT_BIG(*)": 3}]}
            else:
                page = request["page"]
                payload = {
                    "status": "COMPLETE",
                    "data": (
                        [{"ID": 1001, "ra": 10.0}, {"ID": 1002, "ra": 11.0}]
                        if page == 1 else [{"ID": 1003, "ra": 12.0}]
                    ),
                }
            return payload, json.dumps(payload, sort_keys=True).encode()

        with tempfile.TemporaryDirectory() as directory:
            manifest = run(
                filters=filters,
                output_dir=Path(directory),
                selection_rationale="Predeclared TESS target-selection parameter interval.",
                selection_source_url="https://example.org/predeclared-protocol",
                pagesize=2,
                max_records=10,
                query_fn=fake_query,
            )
            self.assertEqual([call["service"] for call in calls], [
                "Mast.Catalogs.Filtered.Tic",
                "Mast.Catalogs.Filtered.Tic.Rows",
                "Mast.Catalogs.Filtered.Tic.Rows",
            ])
            self.assertEqual([call["page"] for call in calls[1:]], [1, 2])
            self.assertEqual(manifest["result"]["returned_row_count"], 3)
            self.assertEqual(len(manifest["result"]["csv_sha256"]), 64)
            with (Path(directory) / "tic_sampling_frame.csv").open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual([row["tic_id"] for row in rows], ["1001", "1002", "1003"])
            self.assertTrue(all(row["selection_rationale"] for row in rows))
            self.assertTrue((Path(directory) / "mast_count_response.json").exists())

    def test_refuses_over_limit_before_row_download(self):
        calls = []

        def fake_query(request, timeout):
            calls.append(request)
            payload = {"status": "COMPLETE", "data": [{"COUNT_BIG(*)": 100}]}
            return payload, json.dumps(payload).encode()

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "exceeds max_records"):
                run(
                    filters=[{"paramName": "Tmag", "values": [{"min": 8, "max": 10}]}],
                    output_dir=Path(directory),
                    selection_rationale="Predeclared criteria.",
                    selection_source_url="https://example.org/protocol",
                    max_records=10,
                    query_fn=fake_query,
                )
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
