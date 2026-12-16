import hashlib
import tempfile
import unittest
from pathlib import Path

from unseen.tess_vsx_variable_audit import (
    build_vsx_audit,
    normalize_tic,
    read_candidate_frame,
    run_audit,
)


class FakeTable:
    colnames = ["OID", "Name", "V", "RAJ2000", "DEJ2000", "Type", "Period"]

    def __init__(self, rows):
        self.rows = rows

    def __len__(self):
        return len(self.rows)

    def __iter__(self):
        return iter(self.rows)


class FakeClient:
    def __init__(self, mirror, attempts):
        self.mirror = mirror
        self.attempts = attempts

    def query_region(self, coordinate, radius, catalog):
        self.attempts.append((self.mirror, catalog))
        if self.mirror == "vizier.cfa.harvard.edu":
            raise OSError("simulated mirror outage")
        return [FakeTable([
            {"OID": 12, "Name": "V1234 Cen", "V": 0, "RAJ2000": 10.0002, "DEJ2000": -20.0, "Type": "EA", "Period": 2.5}
        ])]


class TessVsxVariableAuditTests(unittest.TestCase):
    def test_normalizes_tic_identifiers(self):
        self.assertEqual(normalize_tic("TIC 000123"), "123")
        self.assertEqual(normalize_tic("123.0"), "123")

    def test_reads_and_sorts_candidate_coordinates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.csv"
            path.write_text(
                "tic_id,ra,dec\n456,11,-21\n123,10,-20\n",
                encoding="utf-8",
            )
            rows = read_candidate_frame(path)
            self.assertEqual([item["tic_id"] for item in rows], ["123", "456"])

    def test_vsx_audit_uses_mirror_fallback_and_records_positional_match(self):
        attempts = []

        def factory(**kwargs):
            return FakeClient(kwargs["vizier_server"], attempts)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frame = root / "frame.csv"
            frame.write_text("tic_id,ra,dec\n123,10,-20\n", encoding="utf-8")
            report = run_audit(frame, root / "out", vizier_factory=factory)
            self.assertEqual(attempts, [
                ("vizier.cfa.harvard.edu", "B/vsx/vsx"),
                ("vizier.idia.ac.za", "B/vsx/vsx"),
            ])
            self.assertEqual(report["summary"]["targets_with_positional_vsx_matches"], 1)
            target = report["targets"][0]
            self.assertEqual(target["membership_status"], "positional_vsx_match_within_query_radius")
            self.assertAlmostEqual(target["matches"][0]["angular_separation_arcsec"], 0.72, places=2)
            self.assertIn("does not prove", target["permitted_interpretation"])

    def test_successful_empty_query_is_not_a_non_variable_conclusion(self):
        class EmptyClient:
            def query_region(self, coordinate, radius, catalog):
                return []

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frame = root / "frame.csv"
            frame.write_text("tic_id,ra,dec\\n123,10,-20\\n", encoding="utf-8")
            report = run_audit(
                frame,
                root / "out",
                vizier_factory=lambda **kwargs: EmptyClient(),
            )
            target = report["targets"][0]
            self.assertEqual(target["membership_status"], "no_vsx_entry_within_query_radius")
            self.assertIn("not evidence", target["permitted_interpretation"])

    def test_rejects_invalid_or_out_of_range_match_radius(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frame = root / "frame.csv"
            frame.write_text("tic_id,ra,dec\n123,10,-20\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                run_audit(frame, root / "out", radius_arcsec=0)

    def test_build_report_requires_exact_candidate_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frame = root / "frame.csv"
            frame.write_text("tic_id,ra,dec\n123,10,-20\n", encoding="utf-8")
            candidates = read_candidate_frame(frame)
            with self.assertRaisesRegex(ValueError, "exactly match"):
                build_vsx_audit(
                    frame,
                    candidates,
                    [],
                    radius_arcsec=5,
                    retrieved_at_utc="2026-12-16T00:00:00+00:00",
                )


if __name__ == "__main__":
    unittest.main()
