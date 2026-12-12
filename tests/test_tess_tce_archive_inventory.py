"""Tests for metadata-only TESS TCE archive inventory."""

import unittest
from datetime import datetime, timezone
from urllib.parse import urlparse

from unseen.tess_tce_archive_inventory import (
    ARCHIVE_ROOT,
    AREAS,
    build_inventory,
    parse_directory_listing,
    parse_product_prefix,
)


class FakeResponse:
    def __init__(self, body=b"", status=200, headers=None):
        self.body = body
        self.status = status
        self.headers = headers or {}

    def getcode(self):
        return self.status

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]

    def close(self):
        pass


class TessTceArchiveInventoryTests(unittest.TestCase):
    def test_directory_parser_accepts_only_tce_csvs_under_archive_root(self):
        html = """
        <a href="tess2026250113507-s0108-s0108_dvr-tcestats.csv">valid</a>
        <a href="https://archive.stsci.edu/missions/tess/catalogs/tce/prev_ver/tess2018206190142-s0001-s0001_dvr-tcestats.csv">old</a>
        <a href="https://example.test/tess2026250113507-s0108-s0108_dvr-tcestats.csv">external</a>
        <a href="notes.txt">not a catalog</a>
        """
        found = parse_directory_listing(html, ARCHIVE_ROOT)
        self.assertEqual(len(found), 2)
        self.assertTrue(all(url.startswith(ARCHIVE_ROOT) for url in found))
        self.assertEqual(found, sorted(found))

    def test_prefix_parser_keeps_metadata_and_header_but_not_candidate_row(self):
        prefix = (
            b"#Select Statistics Per TCE From the Data Validation XML Files\n"
            b"#Mission = TESS\n#Search = tess2026250113507\n"
            b"#Sectors = s0108-s0108\n#Created Date = 2026-11-07\n#\n"
            b"tceid,ticid,tce_period,tce_duration,tce_depth,tce_model_snr\n"
            b"00000000001-01,123456789,3.2,2.0,500,12.4\n"
        )
        parsed = parse_product_prefix(prefix)
        self.assertEqual(parsed["product_preamble"]["created_date"], "2026-11-07")
        self.assertEqual(parsed["product_preamble"]["sectors"], "s0108-s0108")
        self.assertEqual(parsed["columns"], ["tceid", "ticid", "tce_period", "tce_duration", "tce_depth", "tce_model_snr"])
        self.assertNotIn("123456789", str(parsed))
        self.assertEqual(len(parsed["columns_sha256"]), 64)

    def test_inventory_records_distinct_areas_and_does_not_claim_first_availability(self):
        filename = "tess2026250113507-s0108-s0108_dvr-tcestats.csv"
        old_filename = "tess2018206190142-s0001-s0001_dvr-tcestats.csv"
        new_filename = "tess2025071153929-s0090-s0090_dvr-tcestats.csv"
        headers = b"tceid,ticid,tce_period\n0001-01,98765,2.0\n"

        def fake_open(request, timeout):
            url = request.full_url
            method = request.get_method()
            if url in AREAS.values():
                area = next(name for name, value in AREAS.items() if value == url)
                names = {
                    "current": [filename],
                    "prev_ver": [old_filename],
                    "new_versions": [new_filename],
                }[area]
                padding = " " * 9000 if area == "current" else ""
                html = (padding + "".join(f'<a href="{name}">{name}</a>' for name in names)).encode()
                return FakeResponse(html)
            if method == "HEAD":
                return FakeResponse(status=200, headers={"Content-Length": "1234", "Last-Modified": "Wed, 12 Dec 2018 21:09:46 GMT", "ETag": '"abc"', "Content-Type": "text/csv"})
            body = b"#Mission = TESS\n#Created Date = 2025-01-01\n#\n" + headers
            return FakeResponse(body, status=206, headers={"Last-Modified": "Wed, 12 Dec 2018 21:09:46 GMT"})

        inventory = build_inventory(
            observed_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
            opener=fake_open,
            max_workers=1,
        )
        self.assertEqual(inventory["record_count"], 3)
        self.assertEqual(inventory["directory_counts"], {"current": 1, "prev_ver": 1, "new_versions": 1})
        self.assertFalse(inventory["mission_rows_saved"])
        self.assertIn("Neither field alone proves when a file first became publicly available", inventory["availability_interpretation"])
        self.assertEqual({row["archive_area"] for row in inventory["records"]}, set(AREAS))
        self.assertNotIn("98765", str(inventory))
        self.assertTrue(all(row["product_preamble"]["created_date"] == "2025-01-01" for row in inventory["records"]))
        self.assertEqual(urlparse(inventory["records"][0]["url"]).netloc, "archive.stsci.edu")


if __name__ == "__main__":
    unittest.main()
