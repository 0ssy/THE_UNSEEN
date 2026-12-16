import csv
import json
import tempfile
import unittest
from pathlib import Path

from unseen.nea_tic_membership_audit import (
    COUNT_QUERY,
    DATA_QUERY,
    audit,
    find_tic_column,
    normalise_tic,
    parse_csv,
)


class NeaTicMembershipAuditTests(unittest.TestCase):
    def test_normalises_tic_and_rejects_invalid_identifiers(self):
        self.assertEqual(normalise_tic("TIC 000123"), "000123")
        with self.assertRaises(ValueError):
            normalise_tic("123.0")
        with self.assertRaises(ValueError):
            normalise_tic("not-a-tic")

    def test_finds_tic_column_alias(self):
        self.assertEqual(find_tic_column(["hostname", "TIC ID"]), "TIC ID")
        with self.assertRaises(ValueError):
            find_tic_column(["hostname", "ra"])

    def test_parse_csv(self):
        fields, rows = parse_csv("row_count\n2\n")
        self.assertEqual(fields, ["row_count"])
        self.assertEqual(rows[0]["row_count"], "2")

    def test_audits_membership_without_turning_nonmatch_into_absence(self):
        calls = []

        def fake_query(query, timeout):
            calls.append(query)
            if query == COUNT_QUERY:
                return b"row_count\n2\n", "row_count\n2\n"
            self.assertEqual(query, DATA_QUERY)
            payload = (
                "pl_name,hostname,tic_id,pl_controv_flag,discoverymethod,disc_year,disc_facility,sy_pnum,sy_snum\n"
                "Example b,Example,123,0,Transit,2020,TESS,1,1\n"
                "Example c,Example,456,0,Radial Velocity,2021,Other,2,1\n"
            )
            return payload.encode(), payload

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "candidate.csv"
            frame.write_text("tic_id\n123\n999\n", encoding="utf-8")
            result = audit(
                frame, root / "out", max_records=10, query_fn=fake_query
            )
            self.assertEqual(calls, [COUNT_QUERY, DATA_QUERY])
            matched, unmatched = result["membership_results"]
            self.assertEqual(matched["membership_status"],
                             "matched_noncontroversial_pscomppars_record")
            self.assertEqual(matched["matched_planet_records"][0]["planet_name"], "Example b")
            self.assertEqual(unmatched["membership_status"],
                             "no_matching_record_in_this_snapshot")
            self.assertIn("not evidence", " ".join(result["interpretation_limits"]))
            self.assertTrue((root / "out" / "nea_pscomppars_snapshot.csv").exists())
            self.assertEqual(len(result["candidate_frame"]["sha256"]), 64)

    def test_count_limit_stops_before_data_download(self):
        calls = []

        def fake_query(query, timeout):
            calls.append(query)
            return b"row_count\n500\n", "row_count\n500\n"

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "candidate.csv"
            frame.write_text("tic_id\n123\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exceeds max_records"):
                audit(frame, root / "out", max_records=10, query_fn=fake_query)
        self.assertEqual(calls, [COUNT_QUERY])


if __name__ == "__main__":
    unittest.main()
