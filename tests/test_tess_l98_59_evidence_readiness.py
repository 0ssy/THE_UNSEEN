import csv, hashlib, json, tempfile, unittest
from pathlib import Path
from unseen.tess_l98_59_evidence_readiness import build_readiness_report

class TessL9859EvidenceReadinessTests(unittest.TestCase):
    def _fixtures(self, root):
        frame = root / "frame.csv"
        with frame.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["tic_id", "ra", "dec"])
            writer.writeheader()
            writer.writerows([{"tic_id":"101","ra":"1","dec":"2"},{"tic_id":"202","ra":"3","dec":"4"}])
        digest = hashlib.sha256(frame.read_bytes()).hexdigest()
        source = {"audit_id":"source-test","candidate_frame":{"csv_sha256":digest},
          "summary":{"quiet_star_labels_assigned":0,"astrophysical_absence_labels_assigned":0},
          "targets":[{"tic_id":"101","review_flags":[],"source_membership":{}},{"tic_id":"202","review_flags":["VSX review"],"source_membership":{}}]}
        spoc = {"audit_id":"spoc-test","audit_status":"completed","provenance":{"candidate_frame_csv_sha256":digest},
          "summary":{"target_count":2,"targets_with_verified_public_products":2,"targets_without_matching_public_products":0,"targets_with_download_errors":0,"targets_with_incomplete_inventory_or_integrity":0,"truncated_target_count":0},
          "targets":[{"tic_id":"101","product_count":2,"sector_ids":[1,2]},{"tic_id":"202","product_count":1,"sector_ids":[3]}]}
        exomast = {"cohort_id":"exomast-test","selection_protocol":{"candidate_frame_csv_sha256":digest},
          "targets":[{"target_id":"TIC 101","sector_ids":[1,2]},{"target_id":"TIC 202","sector_ids":[3]}]}
        tce = {"audit_id":"THE_UNSEEN_TESS_L98_59_EXACT_CONTEXT_TCE_LINKAGE_2026_12_16",
          "summary":{"identity_context_gate_passed":True,"download_or_processing_errors":0,
            "identity_failure_records":0,"detector_evaluation_authorized":False,
            "exact_context_records_found":1,"records_processed":1,"supported_same_search_candidate_links":0,
            "precision_limited_only_measurement_links":1,"material_or_unresolved_measurement_conflict_links":0,
            "skipped_different_or_unverified_context_records":2},
          "targets":[{"tic_id":"101","exact_context_tce_numbers":[],"precision_limited_only_count":0,
            "material_or_unresolved_conflict_count":0,"skipped_different_context_count":0},
            {"tic_id":"202","exact_context_tce_numbers":[1],"precision_limited_only_count":1,
            "material_or_unresolved_conflict_count":0,"skipped_different_context_count":2}]}
        paths=[]
        for name, value in (("source.json",source),("spoc.json",spoc),("exomast.json",exomast),("tce.json",tce)):
            path=root/name; path.write_text(json.dumps(value),encoding="utf-8"); paths.append(path)
        return frame, *paths
    def test_readiness_is_not_a_scientific_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce=self._fixtures(Path(tmp))
            report=build_readiness_report(frame,source,spoc,exomast,tce)
            self.assertEqual(report["summary"]["candidate_count"],2)
            self.assertEqual(report["summary"]["quiet_star_controls_admitted"],0)
            self.assertEqual(report["summary"]["positive_detection_labels_admitted"],0)
            self.assertEqual(report["summary"]["exact_context_tce_records"],1)
            self.assertEqual(report["summary"]["strictly_supported_same_search_candidate_links"],0)
            self.assertFalse(report["summary"]["detector_evaluation_authorized"])
            self.assertEqual(report["targets"][1]["exact_context_tce_linkage_state"],"identity_verified_precision_limited_measurement_conflict")
            self.assertEqual(report["targets"][0]["readiness_state"],"candidate_for_independent_review")
            self.assertFalse(report["targets"][0]["quiet_star_control_eligible"])
            self.assertEqual(report["targets"][1]["readiness_state"],"catalogue_review_required")
    def test_rejects_candidate_frame_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce=self._fixtures(Path(tmp))
            payload=json.loads(source.read_text()); payload["candidate_frame"]["csv_sha256"]="0"*64
            source.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError,"exact candidate-frame bytes"):
                build_readiness_report(frame,source,spoc,exomast,tce)
    def test_rejects_sector_scope_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce=self._fixtures(Path(tmp))
            payload=json.loads(exomast.read_text()); payload["targets"][0]["sector_ids"]=[1]
            exomast.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError,"sector scope"):
                build_readiness_report(frame,source,spoc,exomast,tce)
    def test_rejects_incomplete_spoc_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce=self._fixtures(Path(tmp))
            payload=json.loads(spoc.read_text()); payload["summary"]["targets_with_download_errors"]=1
            spoc.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError,"unavailable, failed"):
                build_readiness_report(frame,source,spoc,exomast,tce)

    def test_reads_flat_review_flags_from_frozen_source_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce = self._fixtures(Path(tmp))
            payload = json.loads(source.read_text())
            payload["targets"] = [
                {"tic_id": "101", "exofop": "no_matching_entry_in_these_two_snapshots",
                 "pscomppars": "no_matching_record_in_this_snapshot",
                 "aavso_vsx_status": "no_vsx_entry_within_query_radius"},
                {"tic_id": "202", "exofop": "no_matching_entry_in_these_two_snapshots",
                 "pscomppars": "matched_noncontroversial_pscomppars_record",
                 "review_flag": "PSCompPars imaging association",
                 "aavso_vsx_status": "positional_vsx_match_within_query_radius"},
            ]
            source.write_text(json.dumps(payload))
            report = build_readiness_report(frame, source, spoc, exomast, tce)
            self.assertEqual(report["targets"][0]["readiness_state"], "candidate_for_independent_review")
            self.assertEqual(report["targets"][1]["readiness_state"], "catalogue_review_required")
            self.assertGreaterEqual(len(report["targets"][1]["review_flags"]), 2)

    def test_rejects_tce_identity_gate_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce = self._fixtures(Path(tmp))
            payload = json.loads(tce.read_text())
            payload["summary"]["identity_context_gate_passed"] = False
            tce.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "identity/integrity gate"):
                build_readiness_report(frame, source, spoc, exomast, tce)

    def test_rejects_inconsistent_global_tce_accounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            frame, source, spoc, exomast, tce = self._fixtures(Path(tmp))
            payload = json.loads(tce.read_text())
            payload["summary"]["skipped_different_or_unverified_context_records"] = 3
            tce.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "skipped TCE counts"):
                build_readiness_report(frame, source, spoc, exomast, tce)

if __name__ == "__main__":
    unittest.main()
