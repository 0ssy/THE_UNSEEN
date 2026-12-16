import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from unseen.tess_candidate_source_adjudication import build_adjudication_report


class TessCandidateSourceAdjudicationTests(unittest.TestCase):
    def _inputs(self, root: Path):
        frame = root / "frame.csv"
        frame.write_text(
            "tic_id,ra,dec,Tmag,Teff,logg\n123,10,-20,9.1,3400,4.8\n456,11,-21,9.2,3500,4.9\n",
            encoding="utf-8",
        )
        digest = hashlib.sha256(frame.read_bytes()).hexdigest()
        exofop = {
            "candidate_frame": {"sha256": digest},
            "catalogue_snapshots": [
                {"snapshot_name": "ExoFOP-TESS TOI", "sha256": "a" * 64, "row_count": 10, "unique_tic_count": 9},
                {"snapshot_name": "ExoFOP-TESS CTOI", "sha256": "b" * 64, "row_count": 20, "unique_tic_count": 18},
            ],
            "targets": [
                {"target_id": "TIC 123", "membership_status": "no_matching_entry_in_these_two_snapshots", "toi_matches": [], "ctoi_matches": [], "permitted_interpretation": "Scoped non-match."},
                {"target_id": "TIC 456", "membership_status": "present_in_toi_only", "toi_matches": [{"toi": "1"}], "ctoi_matches": [], "permitted_interpretation": "TOI membership."},
            ],
        }
        nea = {
            "candidate_frame": {"sha256": digest},
            "source": {"table": "pscomppars"},
            "query": {"data_response_sha256": "c" * 64, "count_response_sha256": "d" * 64},
            "snapshot": {"row_count": 100},
            "membership_results": [
                {"tic_id": "123", "membership_status": "no_matching_record_in_this_snapshot", "matched_planet_records": [], "permitted_interpretation": "Scoped non-match."},
                {"tic_id": "456", "membership_status": "matched_noncontroversial_pscomppars_record", "matched_planet_records": [{"planet_name": "Example b", "discovery_method": "Imaging"}], "permitted_interpretation": "TIC membership."},
            ],
        }
        eb = {
            "candidate_frame_sha256": digest,
            "source": {"catalogue_id": "J/ApJS/258/16/tess-ebs", "catalogue_sha256": "e" * 64, "vizier_server": "vizier.cfa.harvard.edu"},
            "catalogue_row_count": 4584,
            "targets": [
                {"target_id": "TIC 123", "membership_status": "no_matching_entry_in_tess_ebs_v1_0", "matched_records": [], "permitted_interpretation": "Scoped non-match."},
                {"target_id": "TIC 456", "membership_status": "matched_in_tess_ebs_v1_0", "matched_records": [{"signal_id": "1"}], "permitted_interpretation": "EB catalogue membership."},
            ],
        }
        return frame, exofop, nea, eb

    def test_joins_source_membership_and_keeps_labels_unassigned(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, exofop, nea, eb = self._inputs(Path(tmp))
            report = build_adjudication_report(frame, exofop, nea, eb)
            self.assertEqual(report["summary"]["candidate_count"], 2)
            self.assertEqual(report["summary"]["exofop_toi_ctoi_match_count"], 1)
            self.assertEqual(report["summary"]["pscomppars_match_count"], 1)
            self.assertEqual(report["summary"]["tess_ebs_match_count"], 1)
            self.assertEqual(report["summary"]["quiet_star_labels_assigned"], 0)
            self.assertEqual(report["targets"][0]["quiet_star_label"], None)
            self.assertEqual(
                report["targets"][1]["source_membership"]["nasa_exoplanet_archive_pscomppars"]["records"][0]["discovery_method"],
                "Imaging",
            )
            self.assertEqual(
                report["targets"][1]["adjudication_state"],
                "candidate_pending_tce_and_public_product_review",
            )

    def test_vsx_positional_matches_are_included_and_hash_locked(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, exofop, nea, eb = self._inputs(Path(tmp))
            digest = hashlib.sha256(frame.read_bytes()).hexdigest()
            vsx = {
                "candidate_frame": {"sha256": digest},
                "source": {
                    "catalogue_id": "B/vsx/vsx",
                    "query_response_sha256": "f" * 64,
                    "positional_match_radius_arcsec": 5.0,
                    "mirror_order": ["vizier.cfa.harvard.edu", "vizier.idia.ac.za"],
                },
                "targets": [
                    {
                        "target_id": "TIC 123",
                        "membership_status": "positional_vsx_match_within_query_radius",
                        "match_count": 1,
                        "matches": [{"Name": "V1234 Cen", "angular_separation_arcsec": 0.72}],
                        "vizier_server": "vizier.idia.ac.za",
                        "permitted_interpretation": "Positional variable-star review flag.",
                    },
                    {
                        "target_id": "TIC 456",
                        "membership_status": "no_vsx_entry_within_query_radius",
                        "match_count": 0,
                        "matches": [],
                        "vizier_server": "vizier.cfa.harvard.edu",
                        "permitted_interpretation": "No entry within radius; not evidence of non-variability.",
                    },
                ],
            }
            report = build_adjudication_report(frame, exofop, nea, eb, vsx)
            self.assertEqual(report["summary"]["aavso_vsx_positional_match_count"], 1)
            self.assertEqual(
                report["targets"][0]["source_membership"]["aavso_vsx"]["records"][0]["Name"],
                "V1234 Cen",
            )
            self.assertIn("AAVSO VSX positional variable-star match", report["targets"][0]["review_flags"][0])
            self.assertEqual(report["targets"][1]["source_membership"]["aavso_vsx"]["status"], "no_vsx_entry_within_query_radius")
            vsx["candidate_frame"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "exact candidate-frame bytes"):
                build_adjudication_report(frame, exofop, nea, eb, vsx)

    def test_rejects_source_audits_from_different_candidate_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, exofop, nea, eb = self._inputs(Path(tmp))
            nea["candidate_frame"]["sha256"] = "f" * 64
            with self.assertRaisesRegex(ValueError, "exact candidate-frame bytes"):
                build_adjudication_report(frame, exofop, nea, eb)

    def test_rejects_missing_or_extra_source_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, exofop, nea, eb = self._inputs(Path(tmp))
            eb["targets"].pop()
            with self.assertRaisesRegex(ValueError, "target set differs"):
                build_adjudication_report(frame, exofop, nea, eb)


if __name__ == "__main__":
    unittest.main()
