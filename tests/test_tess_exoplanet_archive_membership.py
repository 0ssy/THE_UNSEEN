import csv
import json
import tempfile
import unittest
from pathlib import Path

from unseen.tess_exoplanet_archive_membership import (
    audit_tic_planet_membership,
    build_adql_query,
    normalise_tic,
    parse_planet_snapshot,
)


def csv_payload(rows):
    header = "pl_name,hostname,tic_id,discoverymethod,disc_year,pl_controv_flag,pl_orbper,pl_rade\n"
    return (header + "".join(row + "\n" for row in rows)).encode("utf-8")


class TessExoplanetArchiveMembershipTests(unittest.TestCase):
    def test_normalises_numeric_tic_ids(self):
        self.assertEqual(normalise_tic("TIC 001234.0"), "1234")
        with self.assertRaises(ValueError):
            normalise_tic("TIC 0")

    def test_adql_query_contains_only_validated_numeric_tics(self):
        query = build_adql_query(["TIC 123", "456"])
        self.assertIn("tic_id IN (123,456)", query)
        with self.assertRaises(ValueError):
            build_adql_query(["123); DROP TABLE pscomppars"])

    def test_parser_rejects_unrequested_tic_rows(self):
        payload = csv_payload(["Planet b,Star A,123,Transit,2020,0,3.0,1.2"])
        with self.assertRaisesRegex(ValueError, "not requested"):
            parse_planet_snapshot(payload, {"456"})

    def test_writes_snapshot_hashes_and_source_scoped_membership(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "frame.csv"
            frame.write_text(
                "tic_id,selection_rationale\n123,independent frame\n456,independent frame\n",
                encoding="utf-8",
            )
            payload = csv_payload(["Planet b,Star A,123,Transit,2020,0,3.0,1.2"])

            def query_fn(query, timeout):
                self.assertIn("tic_id IN (123,456)", query)
                return payload

            output = root / "audit"
            report = audit_tic_planet_membership(frame, output, query_fn=query_fn)
            saved = json.loads((output / "nasa_exoplanet_archive_tic_membership_audit.json").read_text())
            self.assertEqual(report["summary"]["targets_with_pscomppars_planet_rows"], 1)
            self.assertEqual(report["targets"][0]["membership_status"], "present_in_nasa_exoplanet_archive_pscomppars")
            self.assertEqual(report["targets"][1]["membership_status"], "no_matching_tic_id_in_this_pscomppars_query_snapshot")
            self.assertIn("does not establish", report["targets"][1]["permitted_interpretation"])
            self.assertEqual(len(report["query_batches"][0]["response_sha256"]), 64)
            self.assertEqual(saved["candidate_frame"]["row_count"], 2)

    def test_batches_large_candidate_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "frame.csv"
            frame.write_text(
                "tic_id\n" + "".join(f"{value}\n" for value in range(1, 6)),
                encoding="utf-8",
            )
            queries = []

            def query_fn(query, timeout):
                queries.append(query)
                if "IN (1,2)" in query:
                    return csv_payload(["Planet b,Star A,1,Transit,2020,0,3.0,1.2"])
                if "IN (3,4)" in query:
                    return csv_payload([])
                return csv_payload(["Planet c,Star C,5,Transit,2021,0,5.0,1.1"])

            report = audit_tic_planet_membership(
                frame, root / "audit", batch_size=2, query_fn=query_fn
            )
            self.assertEqual(len(queries), 3)
            self.assertEqual(report["summary"]["query_batch_count"], 3)
            self.assertEqual(report["summary"]["targets_with_pscomppars_planet_rows"], 2)

    def test_rejects_nonempty_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "frame.csv"
            frame.write_text("tic_id\n123\n", encoding="utf-8")
            output = root / "audit"
            output.mkdir()
            (output / "keep.txt").write_text("do not overwrite", encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "not empty"):
                audit_tic_planet_membership(frame, output, query_fn=lambda *_: b"")


if __name__ == "__main__":
    unittest.main()
