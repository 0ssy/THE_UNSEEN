"""Tests for the schema-locked TESS TCE CSV evidence adapter."""

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from unseen.tess_tce_csv_adapter import (
    UnsupportedTceCsvSchemaError,
    _resolve_schema,
    build_tce_csv_evidence,
)


COLUMNS = [
    "tceid", "ticid", "tce_plnt_num", "tce_period", "tce_time0bt",
    "tce_duration", "tce_depth", "tce_depth_err", "tce_full_conv",
    "tce_model_snr", "tce_max_mult_ev", "tce_max_sngle_ev",
    "tce_num_transits", "tce_sectors", "sectors", "boot_fap",
    "tce_robstat", "tce_dicco_mra", "tce_dicco_mdec", "tce_dicco_msky",
    "tce_ditco_mra", "tce_ditco_mdec", "tce_ditco_msky", "tce_ditco_jra",
]
HEADER = ",".join(COLUMNS)
HEADER_SHA256 = hashlib.sha256(HEADER.encode("utf-8")).hexdigest()


def _mapping():
    pairs = {
        "tce_id": "tceid",
        "target_id": "ticid",
        "tce_number": "tce_plnt_num",
        "period_days": "tce_period",
        "epoch_btjd": "tce_time0bt",
        "duration_hours": "tce_duration",
        "depth_ppm": "tce_depth",
        "depth_uncertainty_ppm": "tce_depth_err",
        "fit_converged": "tce_full_conv",
        "fit_snr": "tce_model_snr",
        "maximum_mes": "tce_max_mult_ev",
        "maximum_ses": "tce_max_sngle_ev",
        "observed_transit_count": "tce_num_transits",
        "observed_sectors": "tce_sectors",
        "delivery_sectors": "sectors",
        "bootstrap_significance": "boot_fap",
        "robust_statistic": "tce_robstat",
        "centroid_ra_offset_arcsec": "tce_dicco_mra",
        "centroid_dec_offset_arcsec": "tce_dicco_mdec",
        "centroid_sky_offset_arcsec": "tce_dicco_msky",
        "tic_centroid_ra_offset_arcsec": "tce_ditco_mra",
        "tic_centroid_dec_offset_arcsec": "tce_ditco_mdec",
        "tic_centroid_sky_offset_arcsec": "tce_ditco_msky",
    }
    return {
        key: {"column": column, "source": "test mapping", "unit": "test"}
        for key, column in pairs.items()
    }


class TessTceCsvAdapterTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.csv_path = self.root / "sample.csv"
        self.registry_path = self.root / "registry.json"
        registry = {
            "registry_version": "test-1",
            "source_description": {
                "url": "https://archive.stsci.edu/missions/tess/catalogs/tce/TCE_csv_description.txt",
                "sha256": "a" * 64,
            },
            "schemas": [{
                "schema_id": "test-current-schema",
                "status": "supported",
                "header_sha256": HEADER_SHA256,
                "column_count": len(COLUMNS),
                "required_columns": COLUMNS[:14],
                "field_mapping": _mapping(),
                "unmapped_columns": ["tce_ditco_jra"],
            }],
        }
        self.registry_path.write_text(json.dumps(registry), encoding="utf-8")
        self.row = {
            "tceid": "123456789-1",
            "ticid": "123456789",
            "tce_plnt_num": "1",
            "tce_period": "2.5",
            "tce_time0bt": "1327.5",
            "tce_duration": "3.0",
            "tce_depth": "1000.0",
            "tce_depth_err": "25.0",
            "tce_full_conv": "true",
            "tce_model_snr": "9.2",
            "tce_max_mult_ev": "8.4",
            "tce_max_sngle_ev": "5.2",
            "tce_num_transits": "4",
            "tce_sectors": "1,2",
            "sectors": "1-2",
            "boot_fap": "0.001",
            "tce_robstat": "7.8",
            "tce_dicco_mra": "0.2",
            "tce_dicco_mdec": "0.1",
            "tce_dicco_msky": "0.3",
            "tce_ditco_mra": "0.4",
            "tce_ditco_mdec": "0.5",
            "tce_ditco_msky": "0.6",
            "tce_ditco_jra": "raw-unreviewed-centroid-value",
        }
        self._write_rows([self.row])

    def tearDown(self):
        self.directory.cleanup()

    def _write_rows(self, rows):
        with self.csv_path.open("w", encoding="utf-8", newline="") as handle:
            handle.write("# Mission = TESS\n")
            handle.write("# Search = tess2018206190142\n")
            handle.write("# Sectors = s0001-s0001\n")
            handle.write("# Created Date = 2021-05-12\n")
            handle.write(HEADER + "\n")
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writerows(rows)

    def test_builds_candidate_evidence_without_inventing_observation_metrics(self):
        result = build_tce_csv_evidence(
            self.csv_path,
            tce_id="123456789-1",
            source_url="https://archive.stsci.edu/missions/tess/catalogs/tce/sample.csv",
            registry_path=self.registry_path,
        )
        case = result["evidence_case"]
        self.assertEqual(case["target_id"], "TIC 123456789")
        self.assertEqual(case["signal"]["candidate_present"], True)
        self.assertEqual(case["signal"]["period_days"], 2.5)
        self.assertEqual(case["signal"]["duration_hours"], 3.0)
        self.assertAlmostEqual(case["signal"]["depth_fraction"], 0.001)
        self.assertEqual(case["signal"]["detection_statistic"], 8.4)
        self.assertEqual(case["signal"]["detection_statistic_name"], "maximum_multiple_event_statistic")
        self.assertIsNone(case["observation"]["observed_fraction"])
        self.assertIsNone(case["observation"]["relative_sensitivity"])
        self.assertIsNone(case["observation"]["noise_level"])
        self.assertIsNone(case["observation"]["event_coverage"])
        self.assertIsNone(case["observation"]["cadence_days"])
        self.assertEqual(result["assessment"]["signal_status"], "signal_detected")
        self.assertEqual(result["assessment"]["observation_quality"], "not_assessed")
        self.assertEqual(result["adapter"]["schema_id"], "test-current-schema")
        self.assertEqual(result["adapter"]["adapter_version"], "uere-tess-tce-csv-adapter-v0.2.0")
        self.assertFalse(result["adapter"]["full_raw_csv_row_saved"])
        self.assertEqual(case["provenance"]["archive_product_preamble"]["created_date"], "2021-05-12")
        self.assertEqual(case["provenance"]["selected_row_index_zero_based"], 0)

    def test_unmapped_columns_are_preserved_raw_and_not_interpreted(self):
        result = build_tce_csv_evidence(
            self.csv_path,
            tce_id="123456789-1",
            registry_path=self.registry_path,
        )
        provenance = result["evidence_case"]["provenance"]
        self.assertEqual(provenance["unmapped_source_columns"], ["tce_ditco_jra"])
        self.assertEqual(
            provenance["unmapped_source_fields"],
            {"tce_ditco_jra": "raw-unreviewed-centroid-value"},
        )
        self.assertIn("not interpreted", " ".join(result["evidence_case"]["observation"]["measurement_notes"]).lower())

    def test_nonconverged_fit_values_are_not_promoted_to_standardized_signal_fields(self):
        row = dict(self.row)
        row["tce_full_conv"] = "false"
        self._write_rows([row])
        result = build_tce_csv_evidence(
            self.csv_path, row_index=0, registry_path=self.registry_path
        )
        signal = result["evidence_case"]["signal"]
        self.assertIsNone(signal["period_days"])
        self.assertIsNone(signal["duration_hours"])
        self.assertIsNone(signal["depth_fraction"])
        self.assertEqual(result["evidence_case"]["provenance"]["selected_fit_values"]["period_days"], 2.5)

    def test_row_index_selector_is_zero_based_and_exact(self):
        second = dict(self.row, tceid="123456789-2", tce_plnt_num="2")
        self._write_rows([self.row, second])
        result = build_tce_csv_evidence(
            self.csv_path, row_index=1, registry_path=self.registry_path
        )
        self.assertEqual(result["evidence_case"]["investigation_id"], "TESS-TCECSV-123456789-2")
        self.assertEqual(result["adapter"]["selected_row_index_zero_based"], 1)

    def test_selects_exact_row_by_tic_and_tce_number(self):
        other_target = dict(
            self.row,
            tceid="987654321-1",
            ticid="987654321",
            tce_plnt_num="1",
            tce_period="4.5",
        )
        other_tce = dict(
            self.row,
            tceid="123456789-2",
            tce_plnt_num="2",
            tce_period="3.5",
        )
        self._write_rows([other_target, other_tce, self.row])
        result = build_tce_csv_evidence(
            self.csv_path,
            tic_id="123456789",
            tce_number=1,
            registry_path=self.registry_path,
        )
        case = result["evidence_case"]
        self.assertEqual(case["target_id"], "TIC 123456789")
        self.assertEqual(case["investigation_id"], "TESS-TCECSV-123456789-1")
        self.assertEqual(case["signal"]["period_days"], 2.5)
        self.assertEqual(case["provenance"]["selected_row_index_zero_based"], 2)
        self.assertEqual(
            case["provenance"]["selector"],
            {"tce_id": None, "row_index": None, "tic_id": "123456789", "tce_number": 1},
        )

    def test_rejects_ambiguous_tic_and_tce_number_selector(self):
        duplicate = dict(self.row, tceid="123456789-1-duplicate", tce_period="3.0")
        self._write_rows([self.row, duplicate])
        with self.assertRaisesRegex(ValueError, "identify more than one row"):
            build_tce_csv_evidence(
                self.csv_path,
                tic_id="123456789",
                tce_number=1,
                registry_path=self.registry_path,
            )

    def test_tic_and_tce_number_selector_requires_both_values(self):
        with self.assertRaisesRegex(ValueError, "Provide both tic_id and tce_number"):
            build_tce_csv_evidence(
                self.csv_path,
                tic_id="123456789",
                registry_path=self.registry_path,
            )

    def test_tic_and_tce_number_selector_rejects_non_numeric_or_non_positive_values(self):
        with self.assertRaisesRegex(ValueError, "tic_id must be"):
            build_tce_csv_evidence(
                self.csv_path,
                tic_id="12345X789",
                tce_number=1,
                registry_path=self.registry_path,
            )
        with self.assertRaisesRegex(ValueError, "tce_number must be"):
            build_tce_csv_evidence(
                self.csv_path,
                tic_id="123456789",
                tce_number=0,
                registry_path=self.registry_path,
            )

    def test_duplicate_tce_identifier_is_rejected(self):
        second = dict(self.row, tce_period="3.0")
        self._write_rows([self.row, second])
        with self.assertRaisesRegex(ValueError, "occurs more than once"):
            build_tce_csv_evidence(
                self.csv_path, tce_id="123456789-1", registry_path=self.registry_path
            )

    def test_unknown_or_known_unsupported_schema_is_rejected(self):
        registry = json.loads(self.registry_path.read_text(encoding="utf-8"))
        registry["schemas"] = []
        self.registry_path.write_text(json.dumps(registry), encoding="utf-8")
        with self.assertRaisesRegex(UnsupportedTceCsvSchemaError, "Unrecognized"):
            build_tce_csv_evidence(self.csv_path, row_index=0, registry_path=self.registry_path)

    def test_recognized_legacy_schema_is_rejected_with_reason(self):
        legacy_header = "old_target,old_candidate"
        legacy_hash = hashlib.sha256(legacy_header.encode("utf-8")).hexdigest()
        registry = {
            "schemas": [{
                "schema_id": "legacy-test",
                "status": "known_unsupported",
                "header_sha256": legacy_hash,
                "reason": "legacy field mapping is not reviewed",
            }]
        }
        self.registry_path.write_text(json.dumps(registry), encoding="utf-8")
        with self.assertRaisesRegex(UnsupportedTceCsvSchemaError, "legacy field mapping is not reviewed"):
            _resolve_schema(["old_target", "old_candidate"], legacy_header, self.registry_path)

    def test_non_numeric_mapped_value_is_rejected(self):
        row = dict(self.row, tce_period="not-a-number")
        self._write_rows([row])
        with self.assertRaisesRegex(ValueError, "not numeric"):
            build_tce_csv_evidence(self.csv_path, row_index=0, registry_path=self.registry_path)


    def test_tce_id_selector_uses_registered_identifier_column(self):
        columns = ["archive_tce_key" if item == "tceid" else item for item in COLUMNS]
        header = ",".join(columns)
        registry = json.loads(self.registry_path.read_text(encoding="utf-8"))
        schema = registry["schemas"][0]
        schema["header_sha256"] = hashlib.sha256(header.encode("utf-8")).hexdigest()
        schema["field_mapping"]["tce_id"]["column"] = "archive_tce_key"
        schema["required_columns"] = [
            "archive_tce_key" if item == "tceid" else item
            for item in schema["required_columns"]
        ]
        self.registry_path.write_text(json.dumps(registry), encoding="utf-8")
        row = dict(self.row)
        row["archive_tce_key"] = row.pop("tceid")
        with self.csv_path.open("w", encoding="utf-8", newline="") as handle:
            handle.write("# Mission = TESS\n")
            handle.write("# Search = tess2018206190142\n")
            handle.write("# Sectors = s0001-s0001\n")
            handle.write("# Created Date = 2021-05-12\n")
            handle.write(header + "\n")
            csv.DictWriter(handle, fieldnames=columns).writerow(row)
        result = build_tce_csv_evidence(
            self.csv_path, tce_id="123456789-1", registry_path=self.registry_path
        )
        self.assertEqual(result["evidence_case"]["investigation_id"], "TESS-TCECSV-123456789-1")

    def test_invalid_observed_transit_count_is_rejected(self):
        row = dict(self.row, tce_num_transits="4.5")
        self._write_rows([row])
        with self.assertRaisesRegex(ValueError, "non-negative integer"):
            build_tce_csv_evidence(
                self.csv_path, row_index=0, registry_path=self.registry_path
            )

    def test_source_url_must_be_exact_official_archive_host(self):
        with self.assertRaisesRegex(ValueError, "exact HTTPS MAST"):
            build_tce_csv_evidence(
                self.csv_path,
                row_index=0,
                source_url="https://example.org/tce.csv",
                registry_path=self.registry_path,
            )


if __name__ == "__main__":
    unittest.main()
