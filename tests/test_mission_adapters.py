"""Regression tests for real-mission evidence adapters."""

import csv
import hashlib
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

import numpy as np
from astropy.io import fits

from unseen.evidence_engine import EvidenceReasoningEngine
from unseen.generalise_evidence import ObservationEvidenceInterface
from unseen.gaia_evidence_adapter import build_evidence_case as build_gaia_case, to_record as gaia_to_record
from unseen.kepler_evidence_adapter import build_evidence_case as build_kepler_case, to_record as kepler_to_record
from unseen.tess_archive_adapter import build_evidence_case as build_tess_archive_case, to_record as tess_archive_to_record
from unseen.tess_evidence_adapter import PROJECT_ROOT as TESS_PROJECT_ROOT
from unseen.tess_evidence_adapter import build_evidence_case as build_tess_case


class TessAdapterTests(unittest.TestCase):
    def test_existing_tess_pilot_produces_measured_but_uncalibrated_case(self):
        # Raw MAST query/provenance files are intentionally excluded from Git.
        # Build deterministic metadata fixtures so this integration test is hermetic.
        raw_dir = TESS_PROJECT_ROOT / "data" / "raw"
        with tempfile.TemporaryDirectory(dir=raw_dir) as temporary:
            fixture_dir = Path(temporary)
            mast_search = fixture_dir / "mast_search.csv"
            provenance = fixture_dir / "provenance.json"
            fields = [
                "obs_id", "parent_obsid", "productFilename", "dataURI", "author",
                "mission", "dataRights_products", "calib_level_products",
                "exptime", "t_min", "t_max",
            ]
            with mast_search.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for sector in range(1, 6):
                    writer.writerow({
                        "obs_id": f"TEST-OBS-{sector}",
                        "parent_obsid": f"TEST-PARENT-{sector}",
                        "productFilename": f"tess-test-s{sector:04d}-lc.fits",
                        "dataURI": f"mast:TESS/product/tess-test-s{sector:04d}-lc.fits",
                        "author": "SPOC",
                        "mission": f"TESS Sector {sector}",
                        "dataRights_products": "PUBLIC",
                        "calib_level_products": "2",
                        "exptime": "120.0",
                        "t_min": str(58000 + sector),
                        "t_max": str(58027 + sector),
                    })
            provenance.write_text(json.dumps({"fixture": "hermetic-test"}), encoding="utf-8")

            case = build_tess_case(
                mast_search_file=mast_search,
                raw_provenance_file=provenance,
            )

        self.assertEqual(case.mission, "TESS")
        self.assertEqual(case.observation.usable_observations, 80954)
        self.assertEqual(case.observation.total_observations, 91316)
        self.assertGreater(case.observation.observed_fraction, 0.7)
        self.assertLessEqual(case.observation.observed_fraction, 1.0)
        self.assertGreater(case.observation.cadence_days, 0)
        self.assertGreater(case.observation.largest_gap_days, 1.0)
        self.assertIsNone(case.observation.relative_sensitivity)
        self.assertAlmostEqual(case.signal.depth_fraction, 0.006496868366725387, places=12)
        self.assertFalse(case.signal.independent_validation)
        self.assertEqual(case.provenance["dataset_type"], "real_tess_processed_observation")
        products = case.provenance["archive_products"]
        self.assertEqual([product["sector"] for product in products], [1, 2, 3, 4, 5])
        self.assertTrue(all(product["obs_id"] and product["data_uri"] for product in products))
        self.assertTrue(any(path.endswith("mast_search.csv") for path in case.provenance["source_file_checksums_sha256"]))
        self.assertNotIn(str(raw_dir), json.dumps(case.provenance))
        record = json.loads(json.dumps({"observations": [asdict(case)]}))
        self.assertEqual(ObservationEvidenceInterface().validate_record(record["observations"][0]), "TESS")


class TessArchiveAdapterTests(unittest.TestCase):
    def test_reads_fits_filters_quality_and_joins_mast_metadata_with_portable_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            light_curve = root / "tess-test-s0014_lc.fits"
            times = np.array([10.00, 10.02, 10.04, 10.06, 10.08, 10.10])
            flux = np.array([1000.0, 1001.0, 999.0, 1002.0, 1000.0, 998.0])
            quality = np.array([0, 0, 0, 1, 0, 0], dtype=np.int32)
            columns = [
                fits.Column(name="TIME", format="D", array=times),
                fits.Column(name="PDCSAP_FLUX", format="D", array=flux),
                fits.Column(name="QUALITY", format="J", array=quality),
            ]
            primary = fits.PrimaryHDU()
            primary.header["OBJECT"] = "TIC 123"
            primary.header["TICID"] = 123
            primary.header["SECTOR"] = 14
            primary.header["PROCVER"] = "spoc-test"
            table = fits.BinTableHDU.from_columns(columns, name="LIGHTCURVE")
            table.header["TIMEDEL"] = 0.02
            table.header["BJDREFI"] = 2457000
            fits.HDUList([primary, table]).writeto(light_curve)

            search_record = root / "mast_search.json"
            search_record.write_text(json.dumps({
                "searches": [{
                    "mission": "TESS",
                    "target_query": "TIC 123",
                    "filters": {"author": "SPOC", "exptime": 120},
                    "products": [{
                        "obsid": "321",
                        "mission": "TESS Sector 14",
                        "author": "SPOC",
                        "sequence_number": "14",
                        "productFilename": light_curve.name,
                        "dataURI": "mast:TESS/product/tess-test-s0014_lc.fits",
                        "dataRights": "PUBLIC",
                        "t_exptime": "120.0",
                    }],
                }],
            }), encoding="utf-8")

            case = build_tess_archive_case(
                [light_curve], "TIC 123", mast_search_record=search_record,
                comparison_group_id="PAIR-1", scope_definition_id="descriptive-coverage-v1",
                comparison_target_id="GaiaDR3Source:123",
                comparison_crossmatch_method="fixture catalog cross-match",
            )
            record = tess_archive_to_record(case)
            serialized = json.dumps(record)
            light_curve_name = light_curve.name

        product = case.provenance["products"][0]
        self.assertEqual(case.mission, "TESS")
        self.assertEqual(case.observation.usable_observations, 5)
        self.assertEqual(case.observation.total_observations, 6)
        self.assertAlmostEqual(case.observation.cadence_days, 0.02)
        self.assertIsNone(case.observation.relative_sensitivity)
        self.assertIsNone(case.observation.event_coverage)
        self.assertIsNone(case.signal)
        self.assertEqual(product["sector"], 14)
        self.assertEqual(product["time_reference_bjd"], 2457000.0)
        self.assertEqual(product["path"], light_curve_name)
        self.assertNotIn("times", product)
        self.assertNotIn("normalized_flux", product)
        self.assertEqual(product["mast_product"]["obsid"], "321")
        self.assertEqual(product["mast_product"]["dataURI"], "mast:TESS/product/tess-test-s0014_lc.fits")
        self.assertEqual(product["mast_product"]["dataRights"], "PUBLIC")
        self.assertEqual(case.provenance["mast_search_record"]["path"], "mast_search.json")
        self.assertNotIn(str(root), serialized)
        self.assertEqual(record["comparison_group_id"], "PAIR-1")
        self.assertEqual(ObservationEvidenceInterface().validate_record(record), "TESS")
        self.assertEqual(EvidenceReasoningEngine().assess(case).signal_status, "inconclusive")

    def test_duplicate_mast_filename_matches_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            product = root / "same.fits"
            primary = fits.PrimaryHDU()
            primary.header["OBJECT"] = "TIC 123"
            table = fits.BinTableHDU.from_columns([
                fits.Column(name="TIME", format="D", array=np.array([1.0, 1.02])),
                fits.Column(name="PDCSAP_FLUX", format="D", array=np.array([10.0, 11.0])),
                fits.Column(name="QUALITY", format="J", array=np.array([0, 0], dtype=np.int32)),
            ], name="LIGHTCURVE")
            table.header["TIMEDEL"] = 0.02
            fits.HDUList([primary, table]).writeto(product)
            table_record = {
                "searches": [{"mission": "TESS", "products": [
                    {"productFilename": "same.fits"}, {"productFilename": "same.fits"},
                ]}],
            }
            record_path = root / "mast.json"
            record_path.write_text(json.dumps(table_record), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Expected one TESS MAST search row"):
                build_tess_archive_case([product], "TIC 123", mast_search_record=record_path)


class KeplerAdapterTests(unittest.TestCase):
    def _make_fits(self, path):
        times = np.array([100.0, 100.02, 100.04, 100.06, 100.08, 100.10])
        flux = np.array([1000.0, 1001.0, 999.0, 1002.0, 1000.0, 998.0])
        quality = np.array([0, 0, 0, 1, 0, 0], dtype=np.int32)
        columns = [
            fits.Column(name="TIME", format="D", array=times),
            fits.Column(name="PDCSAP_FLUX", format="D", array=flux),
            fits.Column(name="SAP_FLUX", format="D", array=flux),
            fits.Column(name="SAP_QUALITY", format="J", array=quality),
        ]
        primary = fits.PrimaryHDU()
        primary.header["QUARTER"] = 2
        table = fits.BinTableHDU.from_columns(columns, name="LIGHTCURVE")
        table.header["TIMEDEL"] = 0.02
        fits.HDUList([primary, table]).writeto(path)

    def test_reads_quality_filtered_kepler_fits_and_keeps_unknown_search_status(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "kplr-test-llc.fits"
            self._make_fits(path)
            case = build_kepler_case([path], "KIC 1234567")
            path_name = path.name

        self.assertEqual(case.mission, "KEPLER")
        self.assertEqual(case.observation.usable_observations, 5)
        self.assertEqual(case.observation.total_observations, 6)
        self.assertAlmostEqual(case.observation.cadence_days, 0.02)
        self.assertEqual(case.provenance["products"][0]["path"], path_name)
        self.assertNotIn("times", case.provenance["products"][0])
        self.assertNotIn("normalized_flux", case.provenance["products"][0])
        self.assertIsNone(case.observation.event_coverage)
        self.assertIsNone(case.observation.relative_sensitivity)
        self.assertIsNone(case.signal)
        self.assertIn("Kepler light-curve products", case.search_scope)
        self.assertEqual(case.provenance["products"][0]["quarter"], 2)
        self.assertEqual(EvidenceReasoningEngine().assess(case).signal_status, "inconclusive")
        payload = {"observations": [asdict(case)]}
        self.assertEqual(ObservationEvidenceInterface().validate_record(payload["observations"][0]), "KEPLER")

    def test_kepler_non_detection_requires_method_and_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "kplr-test-llc.fits"
            self._make_fits(path)
            with self.assertRaisesRegex(ValueError, "search_scope and detection_method"):
                build_kepler_case([path], "KIC 1234567", candidate_present=False)

    def test_kepler_serializer_exports_group_and_crossmatch_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "kplr-test-llc.fits"
            self._make_fits(path)
            case = build_kepler_case(
                [path], "KIC 1234567", comparison_group_id="PAIR-1",
                scope_definition_id="variability-search-v1",
                comparison_target_id="GaiaDR3Source:123",
                comparison_crossmatch_method="documented catalog cross-match",
            )
        record = kepler_to_record(case)
        self.assertEqual(record["comparison_group_id"], "PAIR-1")
        self.assertEqual(record["provenance"]["comparison_target_id"], "GaiaDR3Source:123")
        self.assertEqual(ObservationEvidenceInterface().validate_record(record), "KEPLER")

    def test_kepler_mast_product_join_preserves_uri_and_sanitizes_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "kplr-test-llc.fits"
            self._make_fits(path)
            search_record = root / "mast.json"
            search_record.write_text(json.dumps({
                "searches": [{
                    "mission": "Kepler",
                    "target_query": "KIC 1234567",
                    "filters": {"author": "Kepler", "exptime": "long"},
                    "products": [{
                        "obsid": "582316",
                        "obs_id": "kplr-test",
                        "mission": "Kepler Quarter 02",
                        "author": "Kepler",
                        "productFilename": path.name,
                        "dataURI": "mast:KEPLER/url/example.fits",
                        "dataRights": "PUBLIC",
                    }],
                }],
            }), encoding="utf-8")
            case = build_kepler_case([path], "KIC 1234567", mast_search_record=search_record)
            root_name = str(root)

        record = kepler_to_record(case)
        product = record["provenance"]["products"][0]
        self.assertEqual(product["path"], path.name)
        self.assertEqual(product["mast_product"]["obsid"], "582316")
        self.assertEqual(product["mast_product"]["dataURI"], "mast:KEPLER/url/example.fits")
        self.assertEqual(product["mast_product"]["dataRights"], "PUBLIC")
        self.assertEqual(record["provenance"]["mast_search_record"]["path"], "mast.json")
        self.assertNotIn(root_name, json.dumps(record))


class GaiaAdapterTests(unittest.TestCase):
    def _make_csv(self, path):
        rows = [
            {"source_id": "123", "band": "G", "time": "10.0", "flux": "100.0", "flux_error": "1.0", "rejected_by_photometry": "false", "solution_id": "dr3", "rejected_by_variability": "false"},
            {"source_id": "123", "band": "G", "time": "10.5", "flux": "102.0", "flux_error": "1.0", "rejected_by_photometry": "false", "solution_id": "dr3", "rejected_by_variability": "true"},
            {"source_id": "123", "band": "G", "time": "11.0", "flux": "98.0", "flux_error": "1.0", "rejected_by_photometry": "true", "solution_id": "dr3", "rejected_by_variability": "false"},
            {"source_id": "123", "band": "BP", "time": "11.2", "flux": "40.0", "flux_error": "1.0", "rejected_by_photometry": "false", "solution_id": "dr3", "rejected_by_variability": "false"},
        ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    def test_filters_by_source_band_and_photometry_quality_not_variability_flag(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "gaia_epoch.csv"
            self._make_csv(path)
            case = build_gaia_case(path, "123", band="G")
            path_name = path.name

        self.assertEqual(case.mission, "GAIA")
        self.assertEqual(case.observation.usable_observations, 2)
        self.assertEqual(case.observation.total_observations, 3)
        self.assertEqual(case.observation.largest_gap_days, 0.5)
        self.assertIsNone(case.observation.observed_fraction)
        self.assertIsNone(case.observation.relative_sensitivity)
        self.assertIsNone(case.observation.event_coverage)
        self.assertIsNone(case.signal)
        self.assertIn("no periodic-transit-search result", case.search_scope)
        self.assertEqual(case.provenance["rows_rejected_by_photometry"], 1)
        self.assertIn("TCB", case.provenance["time_axis"])
        self.assertIn("retained as provenance", case.provenance["variability_processing_flags"])
        self.assertEqual(case.provenance["source_file"], path_name)
        self.assertEqual(EvidenceReasoningEngine().assess(case).signal_status, "inconclusive")
        self.assertEqual(ObservationEvidenceInterface().validate_record(asdict(case)), "GAIA")

    def test_gaia_source_manifest_adds_archive_and_reference_provenance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            csv_path = root / "gaia_epoch.csv"
            self._make_csv(csv_path)
            manifest_path = root / "gaia_manifest.json"
            manifest = {
                "data_provider": "ESA Gaia Archive",
                "tap_url": "https://gea.esac.esa.int/tap-server/tap",
                "source_table": "gaiadr3.epoch_photometry",
                "reference_table": "gaiadr3.vari_rrlyrae",
                "source_table_doi": "10.17876/gaia/dr.3/55",
                "source_table_license": "CC BY-NC 3.0 IGO",
                "source_selection_protocol": "deterministic RR Lyrae test selection",
                "source_query_sha256": "query-sha",
                "retrieved_at_utc": "2026-12-13T00:00:00+00:00",
                "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
                "quality_flag_mapping": {"rejected_by_photometry": "photometry_flag_noisy_data"},
                "source_metadata": {
                    "source_id": "123",
                    "reference_period_days": 0.5123,
                    "reference_period_error_days": 0.0002,
                    "reference_classification": "RRab",
                    "reference_peak_to_peak_g_mag": 0.82,
                    "num_clean_epochs_g": 3,
                },
            }
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            case = build_gaia_case(
                csv_path,
                "123",
                source_manifest_json=manifest_path,
            )
            with self.assertRaisesRegex(ValueError, "source_id does not match"):
                manifest["source_metadata"]["source_id"] = "999"
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                build_gaia_case(csv_path, "123", source_manifest_json=manifest_path)

        self.assertEqual(case.provenance["archive_service"], "ESA Gaia Archive")
        self.assertEqual(case.provenance["source_table_doi"], "10.17876/gaia/dr.3/55")
        self.assertEqual(case.provenance["source_table_license"], "CC BY-NC 3.0 IGO")
        self.assertEqual(case.provenance["reference_classification"], "RRab")
        self.assertAlmostEqual(case.provenance["reference_period_days"], 0.5123)
        self.assertEqual(case.provenance["source_query_sha256"], "query-sha")
        self.assertEqual(case.provenance["source_file_sha256"], manifest["csv_sha256"])
        self.assertEqual(EvidenceReasoningEngine().assess(case).signal_status, "inconclusive")

    def test_gaia_noisy_data_flag_is_summarized_but_not_excluded(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "gaia_noisy_flags.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "source_id", "band", "time", "flux", "flux_error",
                        "rejected_by_photometry", "photometry_flag_noisy_data",
                    ],
                )
                writer.writeheader()
                for index, noisy in enumerate([False, True, False], start=1):
                    writer.writerow({
                        "source_id": "123",
                        "band": "G",
                        "time": index,
                        "flux": 1000 + index,
                        "flux_error": 2,
                        "rejected_by_photometry": False,
                        "photometry_flag_noisy_data": noisy,
                    })
            case = build_gaia_case(path, "123")
        self.assertEqual(case.provenance["usable_rows"], 3)
        self.assertEqual(case.provenance["rows_rejected_by_photometry"], 0)
        self.assertEqual(case.provenance["photometry_flag_noisy_data_count"], 1)
        self.assertAlmostEqual(case.provenance["photometry_flag_noisy_data_fraction"], 1 / 3)

    def test_gaia_candidate_requires_documented_search(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "gaia_epoch.csv"
            self._make_csv(path)
            with self.assertRaisesRegex(ValueError, "search_scope and detection_method"):
                build_gaia_case(path, "123", candidate_present=False)

    def test_gaia_serializer_exports_group_and_crossmatch_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "gaia_epoch.csv"
            self._make_csv(path)
            case = build_gaia_case(
                path, "123", comparison_group_id="PAIR-1",
                scope_definition_id="variability-search-v1",
                comparison_target_id="GaiaDR3Source:123",
                comparison_crossmatch_method="documented catalog cross-match",
            )
        record = gaia_to_record(case)
        self.assertEqual(record["comparison_group_id"], "PAIR-1")
        self.assertEqual(record["provenance"]["comparison_target_id"], "GaiaDR3Source:123")
        self.assertEqual(ObservationEvidenceInterface().validate_record(record), "GAIA")


if __name__ == "__main__":
    unittest.main()
