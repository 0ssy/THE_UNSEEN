"""Tests for public TESS SPOC cohort download selection and provenance."""

import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from astropy.io import fits  # Initialize Astropy before sys.modules patching in tests.

from unseen.fetch_tess_cohort import (
    _lightcurve_to_frame,
    fetch_tess_cohort,
    select_public_spoc_products,
)
from unseen.preprocess_tess_cohort import preprocess_tess_cohort_manifest


def make_search_table():
    return pd.DataFrame([
        {
            "productFilename": "p1.fits",
            "dataURI": "mast:TESS/product/p1.fits",
            "obsid": 101,
            "sequence_number": 1,
            "exptime": 120.0,
            "author": "SPOC",
            "dataRights": "PUBLIC",
            "t_min": 100.0,
            "t_max": 105.0,
            "target_name": "TIC 100001",
            "targetid": 100001,
            "mission": "TESS",
        },
        {
            "productFilename": "p2.fits",
            "dataURI": "mast:TESS/product/p2.fits",
            "obsid": 102,
            "sequence_number": 1,
            "exptime": 20.0,
            "author": "SPOC",
            "dataRights": "PUBLIC",
            "t_min": 100.0,
            "t_max": 105.0,
            "target_name": "TIC 100001",
            "targetid": 100001,
            "mission": "TESS",
        },
        {
            "productFilename": "p3.fits",
            "dataURI": "mast:TESS/product/p3.fits",
            "obsid": 103,
            "sequence_number": 2,
            "exptime": 120.0,
            "author": "SPOC",
            "dataRights": "PRIVATE",
            "t_min": 110.0,
            "t_max": 115.0,
            "target_name": "TIC 100001",
            "targetid": 100001,
            "mission": "TESS",
        },
        {
            "productFilename": "p4.fits",
            "dataURI": "mast:TESS/product/p4.fits",
            "obsid": 104,
            "sequence_number": 2,
            "exptime": 120.0,
            "author": "SPOC",
            "dataRights": "PUBLIC",
            "t_min": 110.0,
            "t_max": 115.0,
            "target_name": "TIC 100001",
            "targetid": 100001,
            "mission": "TESS",
        },
        {
            "productFilename": "p5.fits",
            "dataURI": "mast:TESS/product/p5.fits",
            "obsid": 105,
            "sequence_number": 3,
            "exptime": 120.0,
            "author": "SPOC",
            "dataRights": "PUBLIC",
            "t_min": 120.0,
            "t_max": 125.0,
            "target_name": "TIC 100001",
            "targetid": 100001,
            "mission": "TESS",
        },
    ])


def make_fake_light_curve(sector):
    time = np.arange(200, dtype=float) * 0.02 + (0.0 if sector == 1 else 10.0)
    flux = np.full(time.size, 1000.0) + np.sin(time) * 0.1
    flux_err = np.full(time.size, 0.2)
    quality = np.zeros(time.size, dtype=int)
    return FakeLightCurve(time, flux, flux_err, quality)


class FakeLightCurve:
    def __init__(self, time, flux, flux_err, quality):
        self.time = SimpleNamespace(value=time)
        self.flux = SimpleNamespace(value=flux)
        self.flux_err = SimpleNamespace(value=flux_err)
        self.quality = quality
        self.meta = {"FLUX_COLUMN": "PDCSAP_FLUX"}


class FakeAstropyTable:
    def __init__(self, frame):
        self.frame = frame

    def to_pandas(self):
        return self.frame.copy()


class FakeSearch:
    def __init__(self, frame):
        self.frame = frame.reset_index(drop=True)
        self.table = FakeAstropyTable(self.frame)

    def __getitem__(self, indices):
        return FakeSearch(self.frame.iloc[list(indices)].reset_index(drop=True))

    def download_all(self, *, download_dir, quality_bitmask):
        from astropy.io import fits

        assert quality_bitmask == "none"
        directory = Path(download_dir)
        directory.mkdir(parents=True, exist_ok=True)
        curves = []
        for row in self.frame.to_dict(orient="records"):
            product = row["productFilename"]
            sector = int(row["sequence_number"])
            curve = make_fake_light_curve(sector)
            columns = [
                fits.Column(name="TIME", format="D", array=np.asarray(curve.time.value)),
                fits.Column(name="SAP_FLUX", format="D", unit="electron/s", array=np.asarray(curve.flux.value) + 1.0),
                fits.Column(name="PDCSAP_FLUX", format="D", unit="electron/s", array=np.asarray(curve.flux.value)),
                fits.Column(name="QUALITY", format="J", array=np.asarray(curve.quality)),
            ]
            primary = fits.PrimaryHDU()
            primary.header["BJDREFI"] = 2457000
            primary.header["BJDREFF"] = 0.0
            primary.header["TIMESYS"] = "TDB"
            primary.header["TIMEUNIT"] = "d"
            table = fits.BinTableHDU.from_columns(columns)
            table.header["TIMEUNIT"] = "d"
            table.header["TIMESYS"] = "TDB"
            fits.HDUList([primary, table]).writeto(directory / product)
            curves.append(curve)
        return curves


def fake_lightkurve_module(frame):
    module = ModuleType("lightkurve")
    module.LightCurve = FakeLightCurve

    def search_lightcurve(target_id, *, mission, author, exptime=None):
        if mission != "TESS" or author not in {"SPOC", "TESS-SPOC", "any"}:
            raise AssertionError("Unexpected MAST query arguments.")
        return FakeSearch(frame)

    module.search_lightcurve = search_lightcurve
    return module


class TessCohortFetcherTests(unittest.TestCase):
    def test_product_selection_uses_public_rights_exposure_and_sector(self):
        selected, counts = select_public_spoc_products(
            make_search_table(),
            exptime_seconds=120,
            sector_ids=[1, 2],
        )
        self.assertEqual(selected["productFilename"].tolist(), ["p1.fits", "p4.fits"])
        self.assertEqual(selected["_search_index"].tolist(), [0, 3])
        self.assertEqual(counts["search_result_count"], 5)
        self.assertEqual(counts["selected_public_exposure_sector_count"], 2)
        self.assertEqual(counts["excluded_non_public_count"], 1)
        self.assertEqual(counts["excluded_exposure_count"], 1)
        self.assertEqual(counts["excluded_sector_count"], 1)
        self.assertEqual(counts["excluded_missing_provenance_count"], 0)
        self.assertEqual(counts["available_public_exposure_product_count"], 3)
        self.assertEqual(counts["available_public_exposure_sector_ids"], [1, 2, 3])

    def test_frame_reads_pdcsap_flux_directly_from_fits(self):
        from astropy.io import fits

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.fits"
            time = np.asarray([1.0, 2.0, 3.0])
            sap = np.asarray([90.0, 91.0, 89.0])
            pdcsap = np.asarray([100.0, 101.0, 99.0])
            columns = [
                fits.Column(name="TIME", format="D", unit="d", array=time),
                fits.Column(name="SAP_FLUX", format="D", unit="electron/s", array=sap),
                fits.Column(name="SAP_FLUX_ERR", format="D", unit="electron/s", array=np.ones(3)),
                fits.Column(name="PDCSAP_FLUX", format="D", unit="electron/s", array=pdcsap),
                fits.Column(name="PDCSAP_FLUX_ERR", format="D", unit="electron/s", array=np.full(3, 0.5)),
                fits.Column(name="QUALITY", format="J", array=np.zeros(3, dtype=int)),
            ]
            primary = fits.PrimaryHDU()
            primary.header["BJDREFI"] = 2457000
            primary.header["BJDREFF"] = 0.0
            primary.header["TIMESYS"] = "TDB"
            primary.header["TIMEUNIT"] = "d"
            table = fits.BinTableHDU.from_columns(columns)
            table.header["TIMEUNIT"] = "d"
            table.header["TIMESYS"] = "TDB"
            table.header["CDPP2_0"] = 125.0
            table.header["CROWDSAP"] = 0.875
            table.header["EXPOSURE"] = 0.0204
            fits.HDUList([primary, table]).writeto(path)
            light_curve = SimpleNamespace(
                time=SimpleNamespace(value=time),
                meta={"FLUX_COLUMN": None},
            )
            frame, metadata = _lightcurve_to_frame(light_curve, path, time_system="BTJD")
        np.testing.assert_array_equal(frame["flux"].to_numpy(), pdcsap)
        np.testing.assert_array_equal(frame["time"].to_numpy(), time)
        self.assertEqual(metadata["flux_field"], "PDCSAP_FLUX")
        self.assertTrue(metadata["flux_semantics_verified"])
        self.assertFalse(metadata["lightkurve_flux_array_used"])
        self.assertEqual(metadata["time_reference_bjd"], 2457000.0)
        self.assertEqual(metadata["time_scale_in_fits"], "TDB")
        self.assertEqual(metadata["flux_column_unit"], "electron/s")
        self.assertEqual(metadata["cdpp_2h_ppm"], 125.0)
        self.assertEqual(metadata["cdpp_2h_header_keyword"], "CDPP2_0")
        self.assertEqual(metadata["crowdsap_fraction"], 0.875)
        self.assertEqual(metadata["exposure_days"], 0.0204)
        self.assertGreater(metadata["median_cadence_days"], 0.0)

    def test_sap_fallback_is_explicit_when_pdcsap_is_absent(self):
        from astropy.io import fits

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sap_only.fits"
            columns = [
                fits.Column(name="TIME", format="D", array=np.asarray([1.0, 2.0])),
                fits.Column(name="SAP_FLUX", format="D", array=np.asarray([90.0, 91.0])),
                fits.Column(name="QUALITY", format="J", array=np.zeros(2, dtype=int)),
            ]
            primary = fits.PrimaryHDU()
            primary.header["BJDREFI"] = 2457000
            table = fits.BinTableHDU.from_columns(columns)
            fits.HDUList([primary, table]).writeto(path)
            frame, metadata = _lightcurve_to_frame(
                SimpleNamespace(meta={}), path, time_system="BTJD"
            )
        self.assertEqual(metadata["flux_field"], "SAP_FLUX")
        self.assertTrue(metadata["flux_semantics_verified"])
        self.assertIn("SAP_FLUX column", metadata["flux_semantics_note"])
        self.assertEqual(frame["flux"].tolist(), [90.0, 91.0])

    def test_missing_fits_flux_column_is_rejected(self):
        from astropy.io import fits

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "no_flux.fits"
            primary = fits.PrimaryHDU()
            primary.header["BJDREFI"] = 2457000
            table = fits.BinTableHDU.from_columns([
                fits.Column(name="TIME", format="D", array=np.asarray([1.0, 2.0])),
                fits.Column(name="QUALITY", format="J", array=np.zeros(2, dtype=int)),
            ])
            fits.HDUList([primary, table]).writeto(path)
            with self.assertRaisesRegex(ValueError, "neither PDCSAP_FLUX nor SAP_FLUX"):
                _lightcurve_to_frame(SimpleNamespace(meta={}), path)

    def test_product_selection_accepts_tess_spoc_ffi_provenance(self):
        table = make_search_table()
        table.loc[table["productFilename"] == "p4.fits", "author"] = "TESS-SPOC"
        selected, counts = select_public_spoc_products(
            table,
            exptime_seconds=120,
            sector_ids=[1, 2],
        )
        self.assertEqual(selected["productFilename"].tolist(), ["p1.fits", "p4.fits"])
        self.assertEqual(counts["excluded_author_count"], 0)

    def test_product_selection_can_restrict_to_one_official_author(self):
        table = make_search_table()
        table.loc[table["productFilename"] == "p4.fits", "author"] = "TESS-SPOC"
        selected, counts = select_public_spoc_products(
            table,
            exptime_seconds=120,
            sector_ids=[1, 2],
            allowed_authors=("SPOC",),
        )
        self.assertEqual(selected["productFilename"].tolist(), ["p1.fits"])
        self.assertEqual(counts["excluded_author_count"], 1)

    def test_product_selection_is_deterministic_when_mast_rows_arrive_unsorted(self):
        shuffled = make_search_table().iloc[[4, 3, 2, 1, 0]].reset_index(drop=True)
        selected, _ = select_public_spoc_products(
            shuffled,
            exptime_seconds=120,
            sector_ids=[1, 2],
        )
        self.assertEqual(selected["productFilename"].tolist(), ["p1.fits", "p4.fits"])
        self.assertEqual(selected["_search_index"].tolist(), [4, 1])

    def test_fetcher_refuses_to_overwrite_nonempty_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_manifest = root / "targets.json"
            target_manifest.write_text(json.dumps({
                "schema_version": "1.0",
                "cohort_id": "TEST-OVERWRITE",
                "targets": [{
                    "target_id": "TIC 100001",
                    "selection_rationale": "Synthetic test target.",
                }],
            }))
            output_dir = root / "existing_run"
            output_dir.mkdir()
            (output_dir / "prior_manifest.json").write_text("{}")
            with self.assertRaisesRegex(FileExistsError, "Use a new directory"):
                fetch_tess_cohort(target_manifest, output_dir)

    def test_empty_mast_search_result_is_archive_unavailability(self):
        selected, counts = select_public_spoc_products(pd.DataFrame())
        self.assertTrue(selected.empty)
        self.assertEqual(counts["search_result_count"], 0)
        self.assertEqual(counts["selected_public_exposure_sector_count"], 0)

    def test_missing_product_rights_or_exposure_metadata_is_rejected(self):
        table = make_search_table().drop(columns=["dataRights"])
        with self.assertRaisesRegex(ValueError, "dataRights"):
            select_public_spoc_products(table)

    def test_no_matching_products_are_recorded_as_archive_unavailability(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_manifest = root / "targets.json"
            target_manifest.write_text(json.dumps({
                "schema_version": "1.0",
                "cohort_id": "TEST-UNAVAILABLE",
                "targets": [{
                    "target_id": "TIC 999999",
                    "selection_rationale": "Synthetic test target.",
                    "sector_ids": [99],
                    "selection_metadata": {"reference_status": "test_unavailable"},
                }],
            }))
            fake_module = fake_lightkurve_module(make_search_table())
            with patch.dict(sys.modules, {"lightkurve": fake_module}):
                result, raw_manifest_path = fetch_tess_cohort(
                    target_manifest,
                    root / "raw_download",
                    max_products_per_target=10,
                )
            processed, processed_manifest = preprocess_tess_cohort_manifest(
                raw_manifest_path,
                root / "processed",
            )
            processed_manifest_exists = processed_manifest.is_file()
        self.assertEqual(result["observations"], [])
        self.assertEqual(len(result["unavailable_targets"]), 1)
        self.assertEqual(result["unavailable_targets"][0]["target_selection_metadata"], {"reference_status": "test_unavailable"})
        self.assertIn(
            "not evidence of no TCE",
            result["unavailable_targets"][0]["interpretation"],
        )
        self.assertEqual(processed["observations"], [])
        self.assertEqual(len(processed["unavailable_targets"]), 1)
        self.assertTrue(processed_manifest_exists)

    def test_any_author_query_admits_only_explicit_official_spoc_ffi_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_manifest = root / "targets.json"
            target_manifest.write_text(json.dumps({
                "schema_version": "1.0",
                "cohort_id": "TEST-TESS-SPOC-AUTHOR",
                "targets": [{
                    "target_id": "TIC 100001",
                    "selection_rationale": "Synthetic archive-author test; no astronomical truth label is assigned.",
                    "sector_ids": [1, 2],
                }],
            }))
            table = make_search_table()
            table["author"] = "TESS-SPOC"
            fake_module = fake_lightkurve_module(table)
            with patch.dict(sys.modules, {"lightkurve": fake_module}):
                result, raw_manifest_path = fetch_tess_cohort(
                    target_manifest,
                    root / "raw_download",
                    author="any",
                    exptime_seconds=120,
                    sector_ids=[1, 2],
                    max_products_per_target=10,
                )
            self.assertEqual(len(result["observations"]), 1)
            observation = result["observations"][0]
            self.assertEqual(observation["instrument"], "SPOC")
            self.assertEqual(
                observation["source_files"][0]["mast_product_metadata"]["author"],
                "TESS-SPOC",
            )
            processed, _ = preprocess_tess_cohort_manifest(
                raw_manifest_path,
                root / "processed",
            )
            self.assertEqual(len(processed["observations"]), 1)

    def test_fetcher_preserves_correct_filtered_product_rows_and_preprocessor_consumes_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target_manifest = root / "targets.json"
            target_manifest.write_text(json.dumps({
                "schema_version": "1.0",
                "cohort_id": "TEST-MAST-COHORT",
                "targets": [{
                    "target_id": "TIC 100001",
                    "selection_rationale": "Synthetic test target; no astronomical truth label is assigned.",
                    "sector_ids": [1, 2],
                    "selection_metadata": {"catalog_context": "synthetic test metadata"},
                }],
            }))
            fake_module = fake_lightkurve_module(make_search_table())
            with patch.dict(sys.modules, {"lightkurve": fake_module}):
                result, raw_manifest_path = fetch_tess_cohort(
                    target_manifest,
                    root / "raw_download",
                    sector_ids=[1, 2],
                    max_products_per_target=10,
                )

            self.assertEqual(len(result["observations"]), 1)
            observation = result["observations"][0]
            self.assertEqual(observation["sector_or_quarter_ids"], ["1", "2"])
            self.assertEqual(
                [Path(item["path"]).name for item in observation["source_files"]],
                ["p1.csv", "p4.csv"],
            )
            self.assertEqual(
                [item["mast_product_metadata"]["data_uri"] for item in observation["source_files"]],
                ["mast:TESS/product/p1.fits", "mast:TESS/product/p4.fits"],
            )
            self.assertTrue(all(
                len(item["mast_product_metadata"]["fits_sha256"]) == 64
                for item in observation["source_files"]
            ))
            processed, processed_manifest = preprocess_tess_cohort_manifest(
                raw_manifest_path,
                root / "processed",
            )
            self.assertEqual(len(processed["observations"]), 1)
            self.assertEqual(
                processed["target_manifest_sha256"],
                result["target_manifest_sha256"],
            )
            self.assertEqual(processed["retrieval_started_at_utc"], result["retrieval_started_at_utc"])
            self.assertEqual(processed["retrieved_at_utc"], result["retrieved_at_utc"])
            self.assertIn("lightkurve", processed["fetcher_software_versions"])
            self.assertIn("python", processed["preprocessor_software_versions"])
            self.assertTrue(processed_manifest.is_file())
            self.assertEqual(
                processed["observations"][0]["source_products"][0]["mast_product_metadata"]["data_uri"],
                "mast:TESS/product/p1.fits",
            )
            self.assertEqual(
                processed["observations"][0]["target_selection_metadata"]["catalog_context"],
                "synthetic test metadata",
            )


if __name__ == "__main__":
    unittest.main()
