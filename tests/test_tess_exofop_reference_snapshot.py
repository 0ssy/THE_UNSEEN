import unittest

from unseen.tess_exofop_reference_snapshot import (
    build_candidate_pool,
    parse_csv_snapshot,
)


class ExoFOPReferenceSnapshotTests(unittest.TestCase):
    def test_parses_toi_dispositions_and_preserves_sectors(self):
        payload = (
            b"TIC ID,TOI,TFOPWG Disposition,Sectors,TESS Mag\n"
            b"12345,101.01,FP,1;2,10.4\n"
            b"67890,102.01,PC,3;4,11.2\n"
            b"11111,103.01,CP,5,9.8\n"
        )
        rows = parse_csv_snapshot(payload, "toi")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["disposition_stratum"], "explicit_false_positive_or_nonplanetary")
        self.assertEqual(rows[0]["sectors_raw"], "1;2")
        self.assertEqual(rows[1]["disposition_stratum"], "candidate_only_toi_tce")
        self.assertEqual(rows[2]["disposition_stratum"], "documented_planet_host")

    def test_parses_pipe_delimited_community_table(self):
        payload = (
            b"TIC ID|Candidate TIC ID|CTOI|Candidate Name|Initial Community Disposition\n"
            b"12345|67890|12345.01|Example candidate|Candidate\n"
        )
        rows = parse_csv_snapshot(payload, "ctoi")
        self.assertEqual(rows[0]["tic_id"], "12345")
        self.assertEqual(rows[0]["catalogue_entry_id"], "12345.01")
        self.assertEqual(rows[0]["candidate_tic_id"], "67890")
        self.assertEqual(rows[0]["candidate_name"], "Example candidate")

    def test_ignores_rows_without_a_valid_tic_identifier(self):
        payload = b"TIC ID,TOI,Disposition\nnot-a-tic,1.01,FP\n"
        with self.assertRaises(ValueError):
            parse_csv_snapshot(payload, "toi")

    def test_pool_keeps_toi_and_ctoi_membership_separate(self):
        toi = parse_csv_snapshot(
            b"TIC ID,TOI,Disposition,Sectors\n12345,101.01,FP,1;2\n",
            "toi",
        )
        ctoi = parse_csv_snapshot(
            b"TIC ID,CTOI,Initial Community Disposition\n12345,12345.01,Candidate\n67890,67890.01,Candidate\n",
            "ctoi",
        )
        pool = build_candidate_pool(toi, ctoi)
        self.assertEqual(len(pool), 2)
        first = next(item for item in pool if item["tic_id"] == "12345")
        self.assertTrue(first["catalogue_presence"]["toi_table"])
        self.assertTrue(first["catalogue_presence"]["ctoi_table"])
        self.assertEqual(first["disposition_strata_observed"], ["explicit_false_positive_or_nonplanetary"])
        second = next(item for item in pool if item["tic_id"] == "67890")
        self.assertFalse(second["catalogue_presence"]["toi_table"])
        self.assertTrue(second["catalogue_presence"]["ctoi_table"])

    def test_unknown_disposition_is_not_forced_into_a_stratum(self):
        rows = parse_csv_snapshot(b"TIC ID,TOI,Disposition\n12345,101.01,UNKNOWN\n", "toi")
        self.assertIsNone(rows[0]["disposition_stratum"])


if __name__ == "__main__":
    unittest.main()
