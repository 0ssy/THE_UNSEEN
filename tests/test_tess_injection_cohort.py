"""Tests for multi-observation TESS preprocessing and blind injection recovery."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from unseen.preprocess_tess_cohort import preprocess_tess_cohort_manifest
from unseen.evaluate_tess_injection_cohort import (
    _summarize_trials,
    classify_period_recovery,
    evaluate_tess_injection_cohort,
    inject_box_transit,
    load_processed_observation,
)


def make_raw_source(path, seed=1):
    rng = np.random.default_rng(seed)
    time = np.arange(0.0, 30.0, 0.02)
    flux = 1000.0 * (1.0 + rng.normal(0.0, 0.0001, size=time.size))
    quality = np.zeros(time.size, dtype=int)
    quality[100:105] = 1
    quality[720:724] = 2
    time[10] = np.nan
    flux[20] = np.nan
    pd.DataFrame({
        "time": time,
        "pdcsap_flux": flux,
        "quality": quality,
        "flux_err": np.full(time.size, 0.1),
    }).to_csv(path, index=False)


def make_source_manifest(directory, *, duplicate=False):
    directory = Path(directory)
    raw_dir = directory / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    observations = []
    for index, tic in enumerate(("TIC 100001", "TIC 200002"), start=1):
        filename = f"target_{index}_sector_01.csv"
        make_raw_source(raw_dir / filename, seed=index)
        source_files = [{
            "path": f"raw/{filename}",
            "sector_id": "1",
            "time_column": "time",
            "flux_column": "pdcsap_flux",
            "quality_column": "quality",
            "mast_product_metadata": {
                "data_rights": "PUBLIC",
                "product_filename": f"target_{index}_sector_01.fits",
            },
        }]
        if duplicate and index == 1:
            source_files.append(dict(source_files[0]))
        observations.append({
            "observation_id": f"obs_{index}",
            "target_id": tic,
            "mission": "TESS",
            "instrument": "SPOC",
            "time_system": "BTJD",
            "selection_rationale": "Synthetic test observation; no astronomical label is assigned.",
            "sector_or_quarter_ids": ["1"],
            "source_files": source_files,
        })
    manifest = {
        "schema_version": "1.0",
        "cohort_id": "TEST-TESS-COHORT",
        "observations": observations,
    }
    path = directory / "source_manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


class TessCohortPreprocessingTests(unittest.TestCase):
    def test_preprocesses_multiple_targets_and_preserves_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            result, output_path = preprocess_tess_cohort_manifest(
                source_manifest, Path(directory) / "processed"
            )
            self.assertTrue(output_path.is_file())
            self.assertEqual(len(result["observations"]), 2)
            self.assertEqual(result["observations"][0]["target_id"], "TIC 100001")
            source = result["observations"][0]["source_products"][0]
            self.assertEqual(source["raw_rows"], 1500)
            self.assertGreater(source["usable_rows"], 1400)
            self.assertEqual(source["quality_equals"], 0.0)
            self.assertEqual(len(source["source_sha256"]), 64)
            self.assertEqual(len(source["processed_sha256"]), 64)
            processed = pd.read_csv(
                Path(directory) / "processed" / result["observations"][0]["processed_files"][0]
            )
            self.assertIn("relative_flux", processed.columns)
            self.assertIn("usable_for_initial_analysis", processed.columns)
            self.assertFalse(bool(processed.loc[100, "usable_for_initial_analysis"]))
            self.assertTrue(pd.isna(processed.loc[100, "relative_flux"]))
            self.assertIn("quality_flag_not_accepted", processed.loc[100, "exclusion_reason"])
            self.assertIn("invalid_time", processed.loc[10, "exclusion_reason"])
            self.assertIn("invalid_flux", processed.loc[20, "exclusion_reason"])
            self.assertGreater(
                result["observations"][0]["source_products"][0]["selected_with_valid_flux_error"],
                0,
            )

    def test_preprocessor_rejects_non_spoc_mission(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            manifest = json.loads(source_manifest.read_text())
            manifest["observations"][0]["mission"] = "KEPLER"
            source_manifest.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "must describe TESS SPOC"):
                preprocess_tess_cohort_manifest(
                    source_manifest, Path(directory) / "processed"
                )

    def test_preprocessor_refuses_to_overwrite_prior_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            output_dir = Path(directory) / "processed"
            output_dir.mkdir()
            (output_dir / "prior_result.json").write_text("{}")
            with self.assertRaisesRegex(FileExistsError, "Use a new directory"):
                preprocess_tess_cohort_manifest(source_manifest, output_dir)

    def test_preprocessor_rejects_non_btjd_time_system(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            manifest = json.loads(source_manifest.read_text())
            manifest["observations"][0]["time_system"] = "BKJD"
            source_manifest.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "TESS SPOC BTJD"):
                preprocess_tess_cohort_manifest(
                    source_manifest, Path(directory) / "processed"
                )

    def test_preprocessor_rejects_duplicate_source_basenames(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory, duplicate=True)
            with self.assertRaisesRegex(ValueError, "duplicate source basenames"):
                preprocess_tess_cohort_manifest(
                    source_manifest, Path(directory) / "processed"
                )


class TessBlindInjectionCohortTests(unittest.TestCase):
    def test_box_injection_reports_observed_and_expected_transits(self):
        time = np.arange(0.0, 12.0, 0.02)
        flux = np.zeros_like(time)
        usable = np.ones(time.size, dtype=bool)
        usable[200:300] = False
        result = inject_box_transit(
            time, flux, usable,
            period_days=2.0, depth=0.01, duration_hours=2.0, epoch=0.2,
        )
        self.assertGreaterEqual(result["expected_transit_count"], 5)
        self.assertGreaterEqual(result["observed_transit_count"], 4)
        self.assertLessEqual(
            result["in_transit_cadences_usable"],
            result["in_transit_cadences_all"],
        )
        self.assertIsNotNone(result["observed_transit_fraction"])

    def test_summary_distinguishes_baseline_matches_from_incremental_recovery(self):
        rows = [
            {
                "recovery_status": "exact_period_recovery",
                "baseline_period_status": "not_recovered",
                "baseline_period_already_matched": False,
                "incremental_exact_period_recovery": True,
                "observed_transit_count": 10,
                "expected_transit_count": 10,
                "observed_transit_fraction": 1.0,
            },
            {
                "recovery_status": "exact_period_recovery",
                "baseline_period_status": "exact_period_recovery",
                "baseline_period_already_matched": True,
                "incremental_exact_period_recovery": False,
                "observed_transit_count": 5,
                "expected_transit_count": 10,
                "observed_transit_fraction": 0.5,
            },
            {
                "recovery_status": "harmonic_alias",
                "baseline_period_status": "not_recovered",
                "baseline_period_already_matched": False,
                "incremental_exact_period_recovery": False,
                "harmonic_alias_type": "half_period",
                "observed_transit_count": 2,
                "expected_transit_count": 8,
                "observed_transit_fraction": 0.25,
            },
            {
                "recovery_status": "not_recovered",
                "baseline_period_status": "not_recovered",
                "baseline_period_already_matched": False,
                "incremental_exact_period_recovery": False,
                "observed_transit_count": 1,
                "expected_transit_count": 4,
                "observed_transit_fraction": 0.25,
            },
            {
                "recovery_status": "exact_period_recovery",
                "baseline_period_status": None,
                "baseline_period_already_matched": None,
                "incremental_exact_period_recovery": None,
                "observed_transit_count": 4,
                "expected_transit_count": 4,
                "observed_transit_fraction": 1.0,
            },
        ]
        summary = _summarize_trials(rows)
        self.assertEqual(summary["exact_period_match_count"], 3)
        self.assertEqual(summary["baseline_exact_period_match_count"], 1)
        self.assertEqual(summary["incremental_exact_period_recovery_count"], 1)
        self.assertEqual(summary["exact_period_match_rate"], 0.6)
        self.assertEqual(summary["incremental_exact_period_recovery_rate"], 0.25)
        self.assertAlmostEqual(summary["observed_transit_fraction_mean"], 0.6)
        self.assertEqual(summary["observed_transit_fraction_min"], 0.25)
        self.assertEqual(summary["observed_transit_fraction_max"], 1.0)
        self.assertEqual(summary["mean_observed_transit_count"], 4.4)
        self.assertEqual(summary["mean_expected_transit_count"], 7.2)
        self.assertEqual(summary["harmonic_alias_type_counts"], {"half_period": 1})

    def test_period_recovery_classifies_exact_harmonic_and_miss(self):
        status, error, harmonic = classify_period_recovery(2.0, 2.01, tolerance=0.01)
        self.assertEqual(status, "exact_period_recovery")
        self.assertIsNone(harmonic)
        status, _, harmonic = classify_period_recovery(2.0, 1.0, tolerance=0.01)
        self.assertEqual(status, "harmonic_alias")
        self.assertEqual(harmonic, "half_period")
        status, _, harmonic = classify_period_recovery(2.0, 2.8, tolerance=0.01)
        self.assertEqual(status, "not_recovered")
        self.assertIsNone(harmonic)

    def test_two_target_multi_epoch_blind_evaluation_is_reproducible(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            _, processed_manifest = preprocess_tess_cohort_manifest(
                source_manifest, Path(directory) / "processed"
            )
            kwargs = {
                "periods_days": [2.3],
                "depths": [0.01],
                "injection_durations_hours": [2.0],
                "epochs_per_configuration": 2,
                "min_period_days": 1.0,
                "max_period_days": 4.0,
                "duration_grid_hours": [1.0, 2.0, 3.0],
                "period_grid_size": 400,
                "period_tolerance": 0.01,
                "seed": 73,
            }
            first = evaluate_tess_injection_cohort(processed_manifest, **kwargs)
            second = evaluate_tess_injection_cohort(processed_manifest, **kwargs)

        self.assertEqual(first["summary"]["target_count"], 2)
        self.assertEqual(first["summary"]["processed_target_count"], 2)
        self.assertEqual(first["summary"]["requested_target_count"], 2)
        self.assertEqual(first["summary"]["unavailable_target_count"], 0)
        self.assertEqual(first["summary"]["download_error_target_count"], 0)
        self.assertEqual(first["summary"]["observation_count"], 2)
        self.assertEqual(len(first["source_manifest_sha256"]), 64)
        self.assertIn("astropy", first["evaluator_software_versions"])
        self.assertIn("python", first["evaluator_software_versions"])
        self.assertEqual(first["summary"]["trial_count"], 4)
        self.assertEqual(first["summary"]["eligible_trial_count"], 4)
        self.assertEqual(set(first["summary_by_target"]), {"TIC 100001", "TIC 200002"})
        self.assertEqual(set(first["summary_by_mission"]), {"TESS"})
        self.assertIn("P2.3d_D0.01_T2.0h", first["summary_by_injection_configuration"])
        self.assertEqual(
            [row["epoch_injected"] for row in first["trial_results"]],
            [row["epoch_injected"] for row in second["trial_results"]],
        )
        self.assertEqual(
            [row["recovered_period_days"] for row in first["trial_results"]],
            [row["recovered_period_days"] for row in second["trial_results"]],
        )
        self.assertGreaterEqual(
            first["summary"]["exact_period_match_rate"], 0.5
        )
        self.assertIsNotNone(
            first["summary"]["incremental_exact_period_recovery_rate"]
        )
        for row in first["trial_results"]:
            if row["recovery_status"] in {
                "exact_period_recovery", "harmonic_alias", "not_recovered"
            }:
                self.assertIsNotNone(row["baseline_period_status"])
                self.assertIsNotNone(row["incremental_exact_period_recovery"])
                self.assertIsNotNone(row["bls_power_increased_from_baseline"])
                self.assertIsNotNone(row["recovered_transit_time"])
                self.assertIsNotNone(row["epoch_phase_error_days"])
                self.assertIsNotNone(row["depth_error_fraction"])
                self.assertIsNotNone(row["duration_error_fraction"])
        self.assertTrue(all(
            row["blind_search_grid_points"] == 400
            for row in first["trial_results"]
        ))

    def test_injection_evaluator_rejects_non_tess_instrument_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            _, processed_manifest = preprocess_tess_cohort_manifest(
                source_manifest, Path(directory) / "processed"
            )
            processed = json.loads(processed_manifest.read_text())
            processed["observations"][0]["mission"] = "KEPLER"
            processed_manifest.write_text(json.dumps(processed))
            with self.assertRaisesRegex(ValueError, "supports TESS SPOC BTJD"):
                evaluate_tess_injection_cohort(processed_manifest)

    def test_duplicate_target_instrument_time_system_groups_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory)
            _, processed_manifest = preprocess_tess_cohort_manifest(
                source_manifest, Path(directory) / "processed"
            )
            processed = json.loads(processed_manifest.read_text())
            processed["observations"][1]["target_id"] = processed["observations"][0]["target_id"]
            processed_manifest.write_text(json.dumps(processed))
            with self.assertRaisesRegex(ValueError, "Group all products"):
                evaluate_tess_injection_cohort(processed_manifest)

    def test_combined_products_with_duplicate_times_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source_manifest = make_source_manifest(directory, duplicate=False)
            raw_duplicate = Path(directory) / "raw" / "target_1_sector_02.csv"
            make_raw_source(raw_duplicate, seed=91)
            source_data = json.loads(source_manifest.read_text())
            source_data["observations"][0]["source_files"].append({
                "path": "raw/target_1_sector_02.csv",
                "sector_id": "2",
                "time_column": "time",
                "flux_column": "pdcsap_flux",
                "quality_column": "quality",
            })
            source_manifest.write_text(json.dumps(source_data))
            _, processed_manifest = preprocess_tess_cohort_manifest(
                source_manifest, Path(directory) / "processed"
            )
            processed = json.loads(processed_manifest.read_text())
            processed_manifest.write_text(json.dumps(processed))
            with self.assertRaisesRegex(ValueError, "duplicate or non-increasing timestamps"):
                load_processed_observation(
                    processed_manifest,
                    processed["observations"][0],
                )


if __name__ == "__main__":
    unittest.main()
