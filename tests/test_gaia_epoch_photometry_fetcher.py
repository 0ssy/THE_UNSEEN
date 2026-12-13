"""Tests for the Gaia DR3 epoch-photometry TAP retrieval path."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from unseen.fetch_gaia_epoch_photometry import (
    _G_TRANSIT_ARRAYS,
    _BOOL_FIELDS,
    _INT_FIELDS,
    build_source_query,
    fetch_gaia_epoch_photometry,
)


class FakeTapResult:
    def __init__(self, rows):
        self.rows = rows

    def to_table(self):
        return self.rows


class FakeTapService:
    def __init__(self, row):
        self.row = row
        self.query = None
        self.kwargs = None

    def run_sync(self, query, **kwargs):
        self.query = query
        self.kwargs = kwargs
        return FakeTapResult([self.row])


def make_fake_row(n=3):
    row = {
        "source_id": 1234567890123,
        "solution_id": 1636140000000000000,
        "n_transits": n,
        "pf": 0.5123,
        "pf_error": 0.0002,
        "best_classification": "RRab",
        "peak_to_peak_g": 0.82,
        "num_clean_epochs_g": n,
        "transit_id": np.arange(100, 100 + n),
        "g_transit_time": np.asarray([100.0 + 0.5 * i for i in range(n)]),
        "g_transit_flux": np.asarray([1000.0, 1010.0, 990.0][:n]),
        "g_transit_flux_error": np.asarray([2.0] * n),
        "g_transit_flux_over_error": np.asarray([500.0, 505.0, 495.0][:n]),
        "g_transit_mag": np.asarray([12.1, 12.0, 12.2][:n]),
        "g_transit_n_obs": np.asarray([9, 9, 8][:n]),
        "photometry_flag_noisy_data": np.asarray([False, True, False][:n]),
        "variability_flag_g_reject": np.asarray([False, False, True][:n]),
    }
    for name in _G_TRANSIT_ARRAYS:
        if name in row:
            continue
        if name in _BOOL_FIELDS:
            row[name] = np.asarray([False] * n)
        elif name in _INT_FIELDS:
            row[name] = np.asarray([0] * n)
        else:
            row[name] = np.asarray([1.0] * n)
    return row


class GaiaEpochPhotometryFetcherTests(unittest.TestCase):
    def test_query_selects_rrlyrae_with_minimum_transit_count(self):
        query = build_source_query(42)
        self.assertIn("JOIN gaiadr3.vari_rrlyrae", query)
        self.assertIn("e.n_transits >= 42", query)
        self.assertIn("v.num_clean_epochs_g >= 42", query)
        self.assertIn("ORDER BY e.n_transits DESC, e.source_id ASC", query)
        with self.assertRaisesRegex(ValueError, "at least 2"):
            build_source_query(1)

    def test_fetch_expands_transit_arrays_and_preserves_quality_flags(self):
        service = FakeTapService(make_fake_row())
        with tempfile.TemporaryDirectory() as temporary:
            result = fetch_gaia_epoch_photometry(
                temporary,
                min_transits=3,
                tap_url="https://example.test/tap",
                tap_service=service,
            )
            csv_path = Path(result["csv_path"])
            manifest_path = Path(result["manifest_path"])
            self.assertTrue(csv_path.is_file())
            with csv_path.open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertEqual(service.kwargs, {"language": "ADQL", "maxrec": 1, "timeout": 180})
        self.assertIn("JOIN gaiadr3.vari_rrlyrae", service.query)
        self.assertEqual(len(rows), 3)
        self.assertEqual({row["band"] for row in rows}, {"G"})
        self.assertEqual([row["time"] for row in rows], ["100.0", "100.5", "101.0"])
        self.assertEqual([row["rejected_by_photometry"] for row in rows], ["False", "False", "False"])
        self.assertEqual([row["rejected_by_variability"] for row in rows], ["False", "False", "True"])
        self.assertEqual([row["photometry_flag_noisy_data"] for row in rows], ["False", "True", "False"])
        self.assertEqual(manifest["source_metadata"]["source_id"], "1234567890123")
        self.assertEqual(manifest["source_metadata"]["reference_classification"], "RRab")
        self.assertAlmostEqual(manifest["source_metadata"]["reference_period_days"], 0.5123)
        self.assertEqual(manifest["source_table_license"], "CC BY-NC 3.0 IGO")
        self.assertEqual(
            manifest["quality_flag_mapping"]["rejected_by_photometry"],
            "not available as a whole-transit flag in this table; set false so no transit is excluded on that basis",
        )
        self.assertEqual(manifest["source_metadata"]["rows_flagged_noisy_by_photometry"], 1)
        self.assertIn("TCB", manifest["time_axis"])
        self.assertEqual(manifest["csv_sha256"], manifest["source_metadata"]["raw_csv_sha256"])

    def test_transient_tap_errors_are_retried(self):
        class FlakyTapService(FakeTapService):
            def __init__(self, row):
                super().__init__(row)
                self.attempts = 0

            def run_sync(self, query, **kwargs):
                self.attempts += 1
                if self.attempts == 1:
                    raise TimeoutError("temporary archive timeout")
                return super().run_sync(query, **kwargs)

        service = FlakyTapService(make_fake_row())
        with tempfile.TemporaryDirectory() as temporary:
            from unittest.mock import patch
            with patch("unseen.fetch_gaia_epoch_photometry.time.sleep"):
                result = fetch_gaia_epoch_photometry(
                    temporary,
                    min_transits=3,
                    tap_service=service,
                    max_retries=2,
                    tap_timeout_seconds=45,
                )
        self.assertEqual(service.attempts, 2)
        self.assertEqual(service.kwargs["timeout"], 45)
        self.assertEqual(result["source_id"], "1234567890123")

    def test_mismatched_transit_arrays_are_rejected(self):
        row = make_fake_row()
        row["g_transit_flux_error"] = np.asarray([1.0, 2.0])
        service = FakeTapService(row)
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "inconsistent lengths"):
                fetch_gaia_epoch_photometry(
                    temporary,
                    min_transits=3,
                    tap_service=service,
                )


if __name__ == "__main__":
    unittest.main()
