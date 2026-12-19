import json
from pathlib import Path
import unittest


class TessReferenceComparisonManifestTests(unittest.TestCase):
    def test_manifest_has_scoped_positive_and_no_unjustified_quiet_labels(self):
        path = Path(__file__).parents[1] / "data/manifests/tess_l98_59_reference_comparison_v1.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        targets = manifest["targets"]
        by_id = {row["target_id"]: row for row in targets}

        self.assertEqual(len(targets), 9)
        self.assertEqual(len(by_id), 9)
        positives = [
            row for row in targets
            if row.get("selection_metadata", {}).get("reference_status")
            == "confirmed_transiting_planet_host"
        ]
        self.assertEqual([row["target_id"] for row in positives], ["TIC 307210830"])
        self.assertEqual(
            positives[0]["selection_metadata"]["confirmed_transiting_planets"],
            ["L 98-59 b", "L 98-59 c", "L 98-59 d"],
        )
        self.assertEqual(
            [row["period_days"] for row in positives[0]["selection_metadata"]["reference_periods_days"]],
            [2.2531140, 3.6906764, 7.4507290],
        )
        self.assertEqual(
            by_id["TIC 272232401"]["selection_metadata"]["reference_status"],
            "unresolved_catalogue_flagged",
        )
        self.assertEqual(
            by_id["TIC 359912590"]["selection_metadata"]["reference_status"],
            "unresolved_catalogue_flagged",
        )
        self.assertEqual(
            by_id["TIC 272232401"]["selection_metadata"]["source_adjudication"]["decision"],
            "exclude_from_quiet_control",
        )
        self.assertEqual(
            by_id["TIC 359912590"]["selection_metadata"]["source_adjudication"]["decision"],
            "exclude_from_quiet_control",
        )
        self.assertTrue(all(
            row.get("selection_metadata", {}).get("reference_status")
            != "catalogue_quiet_comparison"
            for row in targets
        ))


if __name__ == "__main__":
    unittest.main()
