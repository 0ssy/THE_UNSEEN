import unittest

from unseen.tess_cohort_manifest import manifest_digest, validate_manifest


def valid_target():
    return {
        "target_id": "TIC 123456",
        "stratum": "catalogue_quiet_comparison",
        "selection_rationale": "Selected by a rule frozen before detector evaluation.",
        "selected_by": "independent_selector",
        "selected_at_utc": "2026-12-14T12:00:00Z",
        "sector_ids": [1, 2],
        "source_refs": [
            {"source_type": "catalogue_query", "title": "Frozen catalogue query", "url": "https://example.org/query"}
        ],
        "catalogue_snapshots": [
            {
                "catalogue": "Exo.MAST TOI",
                "release_or_vintage": "snapshot-2026-12-14",
                "queried_at_utc": "2026-12-14T11:00:00Z",
                "query_description": "Exact TIC cross-match query",
                "snapshot_sha256": "a" * 64,
            }
        ],
        "matched_catalogue_ids": [],
        "disposition_status": "no_matching_entry_in_frozen_catalogues",
        "label_scope": "catalogue_quiet_only",
    }


def valid_manifest():
    return {
        "schema_version": "1.0",
        "cohort_id": "TESS-CONTROLS-TEST",
        "protocol_version": "1.0",
        "frozen_at_utc": "2026-12-14T12:30:00Z",
        "targets": [valid_target()],
    }


class TessCohortManifestTests(unittest.TestCase):
    def test_accepts_complete_catalogue_quiet_record_without_calling_it_absence(self):
        self.assertEqual(validate_manifest(valid_manifest()), [])

    def test_rejects_duplicate_tic_targets(self):
        manifest = valid_manifest()
        duplicate = valid_target()
        duplicate["target_id"] = "tic 123456"
        manifest["targets"].append(duplicate)
        self.assertTrue(any("duplicates TIC 123456" in e for e in validate_manifest(manifest)))

    def test_rejects_catalogue_quiet_as_astrophysical_negative(self):
        manifest = valid_manifest()
        manifest["targets"][0]["label_scope"] = "astrophysical_absence"
        errors = validate_manifest(manifest)
        self.assertTrue(any("catalogue_quiet_only" in e for e in errors))

    def test_rejects_missing_snapshot_digest(self):
        manifest = valid_manifest()
        manifest["targets"][0]["catalogue_snapshots"][0]["snapshot_sha256"] = "unknown"
        self.assertTrue(any("SHA-256" in e for e in validate_manifest(manifest)))

    def test_explicit_false_positive_requires_identifier_and_disposition_source(self):
        manifest = valid_manifest()
        target = manifest["targets"][0]
        target["stratum"] = "explicit_false_positive_or_nonplanetary"
        target["label_scope"] = "documented_catalogue_disposition"
        target["disposition_status"] = "false_positive"
        errors = validate_manifest(manifest)
        self.assertTrue(any("require a source catalogue identifier" in e for e in errors))
        self.assertTrue(any("require a disposition source" in e for e in errors))

    def test_manifest_digest_is_stable(self):
        manifest = valid_manifest()
        self.assertEqual(manifest_digest(manifest), manifest_digest(manifest))


if __name__ == "__main__":
    unittest.main()
