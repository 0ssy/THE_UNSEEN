"""Tests for metadata-only TESS TCE CSV schema probing."""

import tempfile
import unittest
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from urllib.request import Request

from unseen.probe_tess_tce_csv_schema import build_schema_probe


class FakeResponse:
    def __init__(self, body, *, status=200, headers=None):
        self._lines = body.splitlines(keepends=True)
        self._body = body
        self._line_index = 0
        self._read = False
        self._status = status
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value

    def getcode(self):
        return self._status

    def read(self, size=-1):
        self._read = True
        return self._body if size < 0 else self._body[:size]

    def readline(self):
        if self._line_index >= len(self._lines):
            return b""
        line = self._lines[self._line_index]
        self._line_index += 1
        return line

    def close(self):
        pass


class TessTceSchemaProbeTests(unittest.TestCase):
    def test_reads_official_description_and_header_without_consuming_candidate_row(self):
        description = b"# TESS TCE CSV field descriptions\nTICID: target id\n"
        comments = (
            b"# Mission = TESS\n"
            b"# Search = SPOC\n"
            b"# Sectors = 1\n"
            b"# Created Date = 2021-05-12\n"
        )
        previous_csv = comments + b"TARGET_ID,TCE_NUMBER,PERIOD,MES\n" + b"123,1,2.5,9.1\n"
        current_csv = comments + b"TICID,TCEID,PERIOD,MES\n" + b"123,1,2.5,9.1\n"
        responses = {
            "https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt":
                FakeResponse(description, headers={"Last-Modified": "Wed, 12 Dec 2018 00:00:00 GMT"}),
            "https://archive.stsci.edu/missions/tess/catalogs/tce/prev_ver/example.csv":
                FakeResponse(previous_csv, headers={"Content-Length": "100", "Content-Range": "bytes 0-99/1000"}),
            "https://archive.stsci.edu/missions/tess/catalogs/tce/example.csv":
                FakeResponse(current_csv, headers={"Content-Length": "100", "Content-Range": "bytes 0-99/2000"}),
        }
        def opener(request: Request, timeout: float):
            return responses[request.full_url]

        products = (
            {
                "archive_area": "prev_ver",
                "url": "https://archive.stsci.edu/missions/tess/catalogs/tce/prev_ver/example.csv",
            },
            {
                "archive_area": "current",
                "url": "https://archive.stsci.edu/missions/tess/catalogs/tce/example.csv",
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            report, report_path = build_schema_probe(
                directory,
                observed_at=datetime(2026, 12, 13, tzinfo=timezone.utc),
                opener=opener,
                description_url="https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt",
                products=products,
            )
            self.assertTrue(report_path.is_file())
            self.assertTrue((Path(directory) / "TCE_csv_description.txt").is_file())
        self.assertEqual(report["schema_description"]["line_count"], 2)
        self.assertEqual(report["products"][0]["columns"], ["TARGET_ID", "TCE_NUMBER", "PERIOD", "MES"])
        self.assertEqual(report["products"][1]["columns"], ["TICID", "TCEID", "PERIOD", "MES"])
        self.assertFalse(report["schema_comparison"]["same_ordered_columns"])
        self.assertFalse(report["schema_comparison"]["column_sets_equal"])
        self.assertEqual(report["products"][0]["response_content_length_bytes"], 100)
        self.assertEqual(report["products"][0]["total_file_size_bytes"], 1000)
        self.assertEqual(report["products"][1]["total_file_size_bytes"], 2000)
        self.assertFalse(report["candidate_rows_read"])
        self.assertFalse(report["candidate_rows_saved"])
        for response in responses.values():
            if response._body in (previous_csv, current_csv):
                self.assertEqual(response._line_index, 5)
                self.assertFalse(response._read)

    def test_rejects_non_official_product_host(self):
        with tempfile.TemporaryDirectory() as directory:
            def opener(request: Request, timeout: float):
                return FakeResponse(b"public schema description\\n")
            with self.assertRaisesRegex(ValueError, "official HTTPS MAST archive host"):
                build_schema_probe(
                    directory,
                    opener=opener,
                    products=({
                        "archive_area": "external",
                        "url": "https://example.org/tce.csv",
                    },),
                )


if __name__ == "__main__":
    unittest.main()
