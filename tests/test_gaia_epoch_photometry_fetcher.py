"""Tests for Gaia DR3 DataLink epoch-photometry retrieval and normalization."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from astropy.table import Table

from unseen.fetch_gaia_epoch_photometry import (
    fetch_gaia_dr3_epoch_photometry,
)


def _table(source_ids=(123, 123, 123, 123), *, missing=()):
    columns = {
        "source_id": np.asarray(source_ids, dtype=np.int64),
        "band": np.asarray(["G", "G", "BP", "RP"]),
        "time": np.asarray([10.0, 10.5, 10.2, 10.3]),
        "flux": np.asarray([100.0, 102.0, 40.0, 50.0]),
        "flux_error": np.asarray([1.0, 1.1, 2.0, 2.0]),
        "rejected_by_photometry": np.asarray([False, False, True, False]),
        "rejected_by_variability": np.asarray([False, True, False, False]),
        "solution_id": np.asarray([1636148068921376768] * 4, dtype=np.int64),
        "transit_id": np.asarray([11, 12, 13, 14], dtype=np.int64),
    }
    for name in missing:
        columns.pop(name)
    return Table(columns)


class GaiaEpochPhotometryFetcherTests(unittest.TestCase):
    def _mock_load(self, table, captured):
        def load_data(**kwargs):
            captured.update(kwargs)
            archive = Path.cwd() / "datalink_output_test.zip"
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr("EPOCH_PHOTOMETRY_SOURCE.csv", "fixture")
            return (
                {"EPOCH_PHOTOMETRY_SOURCE.csv": [table]},
                str(archive),
            )
        return load_data

    def test_fetches_full_datalink_product_and_writes_flattened_csv_with_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "gaia"
            captured = {}
            with patch(
                "astroquery.gaia.Gaia.load_data",
                side_effect=self._mock_load(_table(), captured),
            ):
                result = fetch_gaia_dr3_epoch_photometry(123, output)

            csv_path = Path(result["csv_path"])
            manifest = json.loads(Path(result["metadata_path"]).read_text())
            self.assertTrue(csv_path.is_file())
            self.assertTrue(Path(result["archive_path"]).is_file())
            self.assertEqual(manifest["source_id"], "123")
            self.assertEqual(manifest["row_count"], 4)
            self.assertEqual(manifest["band_row_counts"], {"BP": 1, "G": 2, "RP": 1})
            self.assertEqual(manifest["valid_data"], False)
            self.assertFalse(manifest["main_tap_epoch_table_used"])
            self.assertTrue(manifest["raw_archive_sha256"])
            self.assertTrue(manifest["flattened_csv_sha256"])
            self.assertEqual(captured["retrieval_type"], "EPOCH_PHOTOMETRY")
            self.assertEqual(captured["data_structure"], "DATAMODEL_STANDARD")
            self.assertEqual(captured["format"], "csv")
            self.assertFalse(captured["valid_data"])
            self.assertEqual(Path.cwd(), Path(__file__).resolve().parents[1])

            rows = csv_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(rows), 5)

    def test_retries_transient_data_link_http_errors_and_records_attempts(self):
        from requests.exceptions import HTTPError

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "gaia"
            captured = {}
            calls = {"count": 0}
            success = self._mock_load(_table(), captured)

            def flaky_load(**kwargs):
                calls["count"] += 1
                if calls["count"] < 3:
                    raise HTTPError("temporary Gaia DataLink HTTP 500")
                return success(**kwargs)

            with patch("astroquery.gaia.Gaia.load_data", side_effect=flaky_load), patch(
                "unseen.fetch_gaia_epoch_photometry.time.sleep"
            ) as sleep:
                result = fetch_gaia_dr3_epoch_photometry(123, output)

            manifest = json.loads(Path(result["metadata_path"]).read_text())
            self.assertEqual(calls["count"], 3)
            self.assertEqual(manifest["retrieval_attempts"], 3)
            self.assertEqual(manifest["retry_delays_seconds"], [15, 30])
            self.assertEqual(sleep.call_count, 2)

    def test_retries_remote_disconnect_and_records_attempts(self):
        from http.client import RemoteDisconnected

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "gaia"
            captured = {}
            calls = {"count": 0}
            success = self._mock_load(_table(), captured)

            def flaky_load(**kwargs):
                calls["count"] += 1
                if calls["count"] == 1:
                    raise RemoteDisconnected("Remote end closed connection without response")
                return success(**kwargs)

            with patch("astroquery.gaia.Gaia.load_data", side_effect=flaky_load), patch(
                "unseen.fetch_gaia_epoch_photometry.time.sleep"
            ) as sleep:
                result = fetch_gaia_dr3_epoch_photometry(123, output)

            manifest = json.loads(Path(result["metadata_path"]).read_text())
            self.assertEqual(calls["count"], 2)
            self.assertEqual(manifest["retrieval_attempts"], 2)
            self.assertEqual(manifest["retry_delays_seconds"], [15])
            sleep.assert_called_once_with(15)

    def test_rejects_product_for_a_different_source_id(self):
        with tempfile.TemporaryDirectory() as temporary:
            captured = {}
            with patch(
                "astroquery.gaia.Gaia.load_data",
                side_effect=self._mock_load(_table((456, 456, 456, 456)), captured),
            ):
                with self.assertRaisesRegex(ValueError, "do not exactly match requested"):
                    fetch_gaia_dr3_epoch_photometry(123, Path(temporary) / "gaia")

    def test_rejects_unexpected_flattened_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            captured = {}
            with patch(
                "astroquery.gaia.Gaia.load_data",
                side_effect=self._mock_load(_table(missing=("flux_error",)), captured),
            ):
                with self.assertRaisesRegex(ValueError, "missing required flattened columns"):
                    fetch_gaia_dr3_epoch_photometry(123, Path(temporary) / "gaia")

    def test_rejects_missing_or_ambiguous_epoch_product(self):
        with tempfile.TemporaryDirectory() as temporary:
            captured = {}
            def empty_load(**kwargs):
                captured.update(kwargs)
                archive = Path.cwd() / "datalink_output_empty.zip"
                with zipfile.ZipFile(archive, "w") as handle:
                    handle.writestr("not_epoch.csv", "fixture")
                return {"OTHER_PRODUCT.csv": [_table()]}, str(archive)
            with patch("astroquery.gaia.Gaia.load_data", side_effect=empty_load):
                with self.assertRaisesRegex(ValueError, "exactly one EPOCH_PHOTOMETRY"):
                    fetch_gaia_dr3_epoch_photometry(123, Path(temporary) / "gaia")


if __name__ == "__main__":
    unittest.main()
