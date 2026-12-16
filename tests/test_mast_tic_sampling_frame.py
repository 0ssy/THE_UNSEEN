import csv
import json
import tempfile
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs
from pathlib import Path

from unseen.mast_tic_sampling_frame import (
    _extract_count,
    _extract_rows,
    build_request,
    encode_mast_request,
    angular_separation_degrees,
    position_bbox_filters,
    mast_query,
    run,
    validate_filters,
    validate_position,
)


class MastTicSamplingFrameTests(unittest.TestCase):
    def test_mast_query_retries_transient_timeout_with_bounded_backoff(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback):
                return False

            def read(self):
                return b'{"status":"COMPLETE","data":[]}'

        with patch(
            "unseen.mast_tic_sampling_frame.urlopen",
            side_effect=[TimeoutError("temporary MAST timeout"), FakeResponse()],
        ) as mocked_urlopen, patch("unseen.mast_tic_sampling_frame.time.sleep") as mocked_sleep:
            parsed, raw = mast_query({"service": "Mast.Catalogs.Filtered.Tic"}, timeout=1)
        self.assertEqual(parsed["status"], "COMPLETE")
        self.assertEqual(raw, b'{"status":"COMPLETE","data":[]}')
        self.assertEqual(mocked_urlopen.call_count, 2)
        mocked_sleep.assert_called_once_with(2.0)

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

    def test_validates_position_and_builds_position_request(self):
        position = validate_position({"ra": 124.5319, "dec": -68.313, "radius": 5})
        self.assertEqual(position, {"ra": 124.5319, "dec": -68.313, "radius": 5.0})
        filters = position_bbox_filters(position)
        self.assertEqual([item["paramName"] for item in filters], ["ra", "dec"])
        self.assertAlmostEqual(filters[0]["values"][0]["min"], 110.9, places=0)
        self.assertAlmostEqual(filters[1]["values"][0]["min"], -73.313)
        request = build_request(
            "Mast.Catalogs.Filtered.Tic",
            "COUNT_BIG(*)",
            filters,
        )
        self.assertNotIn("ra", request["params"])
        self.assertNotIn("radius", request["params"])
        self.assertAlmostEqual(
            angular_separation_degrees(124.5319, -68.313, 124.5319, -68.313),
            0.0,
            places=10,
        )
        self.assertGreater(
            angular_separation_degrees(124.5319, -68.313, 150.0, -68.3),
            5.0,
        )
        with self.assertRaises(ValueError):
            validate_position({"ra": 360, "dec": 0, "radius": 1})
        with self.assertRaises(ValueError):
            validate_position({"ra": 0, "dec": 91, "radius": 1})
        with self.assertRaises(ValueError):
            validate_position({"ra": 0, "dec": 0, "radius": 0})
        wrapped = position_bbox_filters(validate_position({"ra": 1, "dec": 0, "radius": 5}))
        self.assertEqual(len(wrapped[0]["values"]), 2)
        self.assertEqual(wrapped[0]["values"][0]["min"], 0.0)
        self.assertEqual(wrapped[0]["values"][1]["max"], 360.0)

    def test_encodes_request_as_documented_mast_form_field(self):
        payload = {"service": "Mast.Catalogs.Filtered.Tic", "params": {"columns": "COUNT_BIG(*)"}}
        encoded = encode_mast_request(payload).decode("utf-8")
        self.assertEqual(json.loads(parse_qs(encoded)["request"][0]), payload)

    def test_extracts_count_and_rows(self):
        self.assertEqual(_extract_count({"status": "COMPLETE", "data": [{"COUNT_BIG(*)": 42}]}), 42)
        self.assertEqual(_extract_count({"status": "COMPLETE", "data": [{"BIG_COUNTS(*)": 17}]}), 17)
        self.assertEqual(_extract_count({"status": "COMPLETE", "data": [{"Column1": 23}]}), 23)
        self.assertEqual(_extract_rows({"status": "COMPLETE", "data": [{"ID": 123}]}), [{"ID": 123}])
        with self.assertRaises(ValueError):
            _extract_count({"status": "COMPLETE", "data": [{"wrong": 42}]})

    def test_count_first_paged_retrieval_and_provenance(self):
        filters = [{"paramName": "Tmag", "values": [{"min": 8, "max": 10}]}]
        calls = []

        def fake_query(request, timeout):
            calls.append(request)
            if request["service"] == "Mast.Catalogs.Filtered.Tic":
                self.assertNotIn("page", request)
                self.assertNotIn("pagesize", request)
                self.assertNotIn("removenullcolumns", request)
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

    def test_position_query_excludes_anchor_and_preserves_scope(self):
        filters = [{"paramName": "Teff", "values": [{"min": 3200, "max": 3700}]}]
        position = {"ra": 124.5319, "dec": -68.313, "radius": 5}
        calls = []

        def fake_query(request, timeout):
            calls.append(request)
            if request["service"] == "Mast.Catalogs.Filtered.Tic":
                self.assertNotIn("page", request)
                self.assertNotIn("pagesize", request)
                self.assertNotIn("removenullcolumns", request)
                self.assertEqual(request["params"]["columns"], "COUNT_BIG(*)")
                self.assertEqual(
                    {item["paramName"] for item in request["params"]["filters"]},
                    {"Teff", "ra", "dec"},
                )
                payload = {"status": "COMPLETE", "data": [{"Column1": 4}]}
            else:
                self.assertEqual(request["service"], "Mast.Catalogs.Filtered.Tic.Rows")
                self.assertEqual(request["page"], 1)
                self.assertEqual(request["pagesize"], 5000)
                payload = {
                    "status": "COMPLETE",
                    "data": [
                        {"ID": 1002, "ra": 124.5, "dec": -68.3, "Tmag": 9.7},
                        {"ID": 307210830, "ra": 124.5319, "dec": -68.313, "Tmag": 9.41},
                        {"ID": 1001, "ra": 124.6, "dec": -68.3, "Tmag": 9.2},
                        {"ID": 1003, "ra": 150.0, "dec": -68.3, "Tmag": 9.8},
                    ],
                }
            return payload, json.dumps(payload, sort_keys=True).encode()

        with tempfile.TemporaryDirectory() as directory:
            manifest = run(
                filters=filters,
                output_dir=Path(directory),
                selection_rationale="Matched TIC parameter screen around the L 98-59 reference target.",
                selection_source_url="https://heasarc.gsfc.nasa.gov/docs/tess/Target-Pixel-File-Tutorial.html",
                position=position,
                exclude_tic_ids=["TIC 307210830"],
                max_records=10,
                query_fn=fake_query,
            )
            self.assertEqual([call["service"] for call in calls], [
                "Mast.Catalogs.Filtered.Tic",
                "Mast.Catalogs.Filtered.Tic.Rows",
            ])
            self.assertEqual(manifest["result"]["returned_row_count"], 4)
            self.assertEqual(manifest["result"]["within_position_cone_row_count"], 3)
            self.assertEqual(manifest["result"]["outside_position_cone_row_count"], 1)
            self.assertEqual(manifest["result"]["written_row_count"], 2)
            self.assertEqual(manifest["result"]["excluded_row_count"], 1)
            self.assertEqual(manifest["result"]["excluded_tic_ids"], ["307210830"])
            self.assertEqual(manifest["selection_protocol"]["position"]["radius"], 5.0)
            with (Path(directory) / "tic_sampling_frame.csv").open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual([row["tic_id"] for row in rows], ["1001", "1002"])
            self.assertEqual(manifest["result"]["output_ordering"], "ascending_numeric_tic_id")

    def test_refuses_invalid_excluded_tic(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Invalid excluded TIC"):
                run(
                    filters=[{"paramName": "Teff", "values": [{"min": 3200, "max": 3700}]}],
                    output_dir=Path(directory),
                    selection_rationale="Predeclared matching protocol.",
                    selection_source_url="https://example.org/protocol",
                    exclude_tic_ids=["not-a-tic"],
                    query_fn=lambda request, timeout: (_ for _ in ()).throw(AssertionError("query should not run")),
                )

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
