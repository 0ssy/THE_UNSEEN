import csv
import tempfile
import unittest
from pathlib import Path

from unseen.audit_tess_catalogue_membership import (
    audit_membership,
    normalise_tic,
)


class TessCatalogueMembershipAuditTests(unittest.TestCase):
    def test_normalises_tic_identifiers_without_losing_digits(self):
        self.assertEqual(normalise_tic("TIC 001234"), "001234")
        self.assertEqual(normalise_tic("1234"), "1234")

    def test_rejects_non_tic_identifiers(self):
        with self.assertRaises(ValueError):
            normalise_tic("TOI-123.01")

    def test_reports_only_snapshot_scoped_membership(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidates = root / "candidate_frame.csv"
            toi = root / "toi.csv"
            ctoi = root / "ctoi.csv"

            candidates.write_text(
                "tic_id,selection_rationale,selection_source_url\n"
                "TIC 12345,Independent magnitude-matched frame,https://example.org/frame\n"
                "67890,Independent random sample,https://example.org/frame\n",
                encoding="utf-8",
            )
            toi.write_text(
                "TIC ID,TOI,TFOPWG Disposition\n"
                "12345,101.01,FP\n",
                encoding="utf-8",
            )
            ctoi.write_text(
                "TIC ID,CTOI,Initial Community Disposition\n"
                "99999,99999.01,Candidate\n",
                encoding="utf-8",
            )

            report = audit_membership(candidates, toi, ctoi)
            self.assertEqual(report["summary"]["candidate_target_count"], 2)
            first, second = report["targets"]
            self.assertEqual(first["membership_status"], "present_in_toi_only")
            self.assertEqual(
                second["membership_status"],
                "no_matching_entry_in_these_two_exofop_snapshots",
            )
            self.assertIn("not evidence of astrophysical absence", second["permitted_interpretation"])
            self.assertEqual(len(report["catalogue_snapshots"]), 2)
            self.assertEqual(len(report["candidate_frame"]["sha256"]), 64)

    def test_rejects_duplicate_candidate_tics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidates = root / "candidate_frame.csv"
            toi = root / "toi.csv"
            ctoi = root / "ctoi.csv"
            candidates.write_text("tic_id\n12345\nTIC 12345\n", encoding="utf-8")
            toi.write_text("TIC ID,TOI\n12345,101.01\n", encoding="utf-8")
            ctoi.write_text("TIC ID,CTOI\n99999,99999.01\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate TIC 12345"):
                audit_membership(candidates, toi, ctoi)


if __name__ == "__main__":
    unittest.main()
