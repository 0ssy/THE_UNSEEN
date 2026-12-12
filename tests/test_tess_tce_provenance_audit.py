"""Tests for metadata-only TCE schema and point-in-time provenance auditing."""

import unittest

from unseen.tess_tce_provenance_audit import build_registry


class TessTCEProvenanceAuditTests(unittest.TestCase):
    def setUp(self):
        self.inventory = {
            "observed_at_utc": "2026-12-12T12:00:00+00:00",
            "mission_rows_saved": False,
            "records": [
                {
                    "archive_area": "current",
                    "filename": "same-sector.csv",
                    "url": "https://archive.stsci.edu/current/same-sector.csv",
                    "columns": ["ticid", "tceid", "mes"],
                    "columns_sha256": "a" * 64,
                    "product_preamble": {"created_date": "2021-05-12"},
                    "last_modified_http": "Thu, 13 May 2021 00:00:00 GMT",
                },
                {
                    "archive_area": "prev_ver",
                    "filename": "same-sector.csv",
                    "url": "https://archive.stsci.edu/prev_ver/same-sector.csv",
                    "columns": ["ticid", "tceid", "period"],
                    "columns_sha256": "b" * 64,
                    "product_preamble": {"created_date": "2018-12-12"},
                    "last_modified_http": "Wed, 12 Dec 2018 00:00:00 GMT",
                },
            ],
        }

    def test_registers_distinct_headers_and_flags_same_filename_schema_change(self):
        result = build_registry(
            self.inventory,
            decision_time="2022-01-01T00:00:00Z",
        )
        self.assertEqual(result["schema_count"], 2)
        self.assertEqual(result["inventory_record_count"], 2)
        self.assertEqual(len(result["same_filename_schema_changes"]), 1)
        self.assertTrue(result["same_filename_schema_changes"][0]["schema_change_detected"])
        self.assertEqual(
            result["availability_status_counts"],
            {"availability_unproven": 2},
        )
        self.assertFalse(result["mission_rows_saved"])

    def test_header_formatting_hash_changes_do_not_create_false_schema_versions(self):
        inventory = {
            **self.inventory,
            "records": [
                self.inventory["records"][0],
                {
                    **self.inventory["records"][0],
                    "url": "https://archive.stsci.edu/new_versions/same-sector.csv",
                    "archive_area": "new_versions",
                    "columns_sha256": "c" * 64,
                },
            ],
        }
        result = build_registry(
            inventory,
            decision_time="2022-01-01T00:00:00Z",
        )
        self.assertEqual(result["schema_count"], 1)
        self.assertEqual(result["same_filename_schema_changes"], [])
        self.assertEqual(
            len(result["schemas"][0]["observed_header_hashes"]),
            1,
        )

    def test_only_explicit_first_public_availability_can_establish_eligibility(self):
        ledger = {
            "https://archive.stsci.edu/current/same-sector.csv": [{
                "first_publicly_available_at": "2020-01-01T00:00:00Z",
                "evidence_source": "Official release note",
                "source_url": "https://archive.stsci.edu/release-notes/example",
            }],
            "https://archive.stsci.edu/prev_ver/same-sector.csv": [{
                "first_publicly_available_at": "2023-01-01T00:00:00Z",
                "evidence_source": "Official release note",
                "source_url": "https://archive.stsci.edu/release-notes/example",
            }],
        }
        result = build_registry(
            self.inventory,
            decision_time="2022-01-01T00:00:00Z",
            availability_ledger=ledger,
        )
        statuses = {item["archive_area"]: item["availability"]["status"] for item in result["records"]}
        self.assertEqual(statuses["current"], "eligible_with_documented_availability")
        self.assertEqual(statuses["prev_ver"], "not_available_by_decision_time")

    def test_conflicting_availability_evidence_is_not_eligible(self):
        url = self.inventory["records"][0]["url"]
        ledger = {
            url: [
                {
                    "first_publicly_available_at": "2020-01-01T00:00:00Z",
                    "evidence_source": "Release note A",
                    "source_url": "https://archive.stsci.edu/release-notes/a",
                },
                {
                    "first_publicly_available_at": "2021-01-01T00:00:00Z",
                    "evidence_source": "Release note B",
                    "source_url": "https://archive.stsci.edu/release-notes/b",
                },
            ]
        }
        result = build_registry(
            self.inventory,
            decision_time="2022-01-01T00:00:00Z",
            availability_ledger=ledger,
        )
        self.assertEqual(
            result["records"][0]["availability"]["status"],
            "conflicting_availability_evidence",
        )


if __name__ == "__main__":
    unittest.main()
