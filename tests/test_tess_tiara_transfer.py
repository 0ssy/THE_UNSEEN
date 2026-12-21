import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from unseen.evaluate_tess_tiara_transfer import (
    detect_monofind_events,
    effective_transit_weights,
    match_event_centres,
    periodic_trapezoid_model,
    tiara_coefficients,
    tiara_gamma_probability,
    tiara_snr,
    evaluate_tess_tiara_transfer,
    _classify_event_pattern,
    _count_events_by_cycle,
)


class TiaraTransferTests(unittest.TestCase):
    def test_true_duo_counts_one_event_in_each_observing_cycle(self):
        products = [
            {"sector_id": "1", "native_time": np.asarray([0.0])},
            {"sector_id": "27", "native_time": np.asarray([100.0])},
        ]
        counts = _count_events_by_cycle(
            products,
            np.asarray([0.0, 100.0]),
            duration_hours=2.0,
        )
        self.assertEqual(counts, {"cycle1": 1, "cycle3": 1})

    def test_event_pattern_classification_matches_tiara_mono_duo_true_duo_trio_multi(self):
        self.assertEqual(_classify_event_pattern(1, {"cycle1": 1, "cycle3": 0}), "MONO")
        self.assertEqual(_classify_event_pattern(2, {"cycle1": 2, "cycle3": 0}), "DUO")
        self.assertEqual(_classify_event_pattern(2, {"cycle1": 1, "cycle3": 1}), "TRUE_DUO")
        self.assertEqual(_classify_event_pattern(3, {"cycle1": 2, "cycle3": 1}), "TRIO")
        self.assertEqual(_classify_event_pattern(4, {"cycle1": 2, "cycle3": 2}), "MULTI")

    def test_tiara_coefficients_preserve_extrapolation_provenance(self):
        self.assertEqual(tiara_coefficients(1)["source"], "TIaRA linear extrapolation")
        self.assertEqual(tiara_coefficients(2)["source"], "TIaRA linear extrapolation")
        self.assertEqual(tiara_coefficients(3)["source"], "Hsu et al. 2019")
        self.assertAlmostEqual(tiara_coefficients(40)["c"], 0.945075)

    def test_tiara_gamma_probability_is_bounded_and_monotonic(self):
        probabilities = [
            tiara_gamma_probability(snr, 1)
            for snr in (0, 1, 2, 5, 10, 20, 50)
        ]
        self.assertEqual(probabilities[0], 0.0)
        self.assertEqual(probabilities, sorted(probabilities))
        self.assertTrue(all(0.0 <= value <= 0.560547 for value in probabilities))
        self.assertAlmostEqual(probabilities[-1], 0.560547, places=5)

    def test_tiara_snr_uses_cdpp_crowdsap_and_cadence_units(self):
        value = tiara_snr(
            depth_fraction=0.001,
            effective_in_transit_points=4,
            cadence_hours=0.5,
            cdpp_2h_ppm=100,
            crowdsap_fraction=0.8,
        )
        expected = 0.001 * 0.8 * np.sqrt(2) / 0.0001
        self.assertAlmostEqual(value, expected)
        snr_10min = tiara_snr(
            depth_fraction=0.001,
            effective_in_transit_points=12,
            cadence_hours=1.0 / 6.0,
            cdpp_2h_ppm=100,
            crowdsap_fraction=0.8,
        )
        self.assertAlmostEqual(value, snr_10min)

    def test_tiara_snr_rejects_invalid_inputs(self):
        valid = {
            "depth_fraction": 0.001,
            "effective_in_transit_points": 4,
            "cadence_hours": 0.5,
            "cdpp_2h_ppm": 100,
            "crowdsap_fraction": 0.9,
        }
        invalid = [
            {"depth_fraction": -0.1},
            {"effective_in_transit_points": -1},
            {"cadence_hours": 0},
            {"cdpp_2h_ppm": 0},
            {"crowdsap_fraction": 0},
        ]
        for update in invalid:
            with self.subTest(update=update):
                values = dict(valid)
                values.update(update)
                with self.assertRaises(ValueError):
                    tiara_snr(**values)

    def test_effective_transit_weights_count_full_and_ingress_points(self):
        times = np.asarray([-0.04, -0.02, 0.0, 0.02, 0.04, 0.06])
        weights = effective_transit_weights(
            times,
            np.asarray([0.0]),
            duration_hours=2.0,
            ingress_fraction=0.25,
        )
        self.assertEqual(weights.shape, (1, 6))
        np.testing.assert_allclose(weights[0], [0.5, 1.0, 1.0, 1.0, 0.5, 0.0])
        self.assertAlmostEqual(float(np.sum(weights)), 4.0)

    def test_periodic_trapezoid_model_returns_expected_centres_and_flux(self):
        times = np.asarray([0.0, 1.0, 2.0, 3.0, 4.0])
        model, centres = periodic_trapezoid_model(
            times,
            period_days=2.0,
            epoch_btjd=0.0,
            depth_fraction=0.01,
            duration_hours=2.0,
        )
        self.assertTrue(np.any(np.isclose(model, 0.99)))
        self.assertTrue(np.any(np.isclose(centres, 0.0)))
        self.assertTrue(np.any(np.isclose(centres, 2.0)))

    def test_monofind_style_detector_recovers_a_strong_injected_single_event(self):
        rng = np.random.default_rng(2026)
        cadence_days = 0.5 / 24.0
        times = np.arange(0.0, 12.0, cadence_days)
        flux = 1.0 + rng.normal(0.0, 0.0001, size=len(times))
        centre = 6.0
        duration_days = 4.0 / 24.0
        ingress_days = duration_days * 0.1
        delta = np.abs(times - centre)
        half = duration_days / 2.0
        full_half = half - ingress_days
        shape = np.zeros(len(times))
        shape[delta <= full_half] = 1.0
        shoulder = (delta > full_half) & (delta <= half)
        shape[shoulder] = (half - delta[shoulder]) / ingress_days
        injected = flux * (1.0 - 0.003 * shape)

        events = detect_monofind_events(times, injected)
        self.assertTrue(events)
        self.assertLessEqual(
            min(abs(event["centre_btjd"] - centre) for event in events),
            1.0 / 24.0,
        )

    def test_event_matching_is_one_to_one_and_time_bounded(self):
        injected = np.asarray([10.0, 20.0])
        detected = [
            {"centre_btjd": 10.01},
            {"centre_btjd": 10.02},
            {"centre_btjd": 20.01},
        ]
        matches = match_event_centres(injected, detected, duration_hours=2.0)
        self.assertEqual(len(matches), 2)
        self.assertEqual(
            {item["injected_centre_btjd"] for item in matches},
            {10.0, 20.0},
        )

    def test_event_matching_does_not_match_outside_transit_window(self):
        matches = match_event_centres(
            np.asarray([10.0]),
            [{"centre_btjd": 10.2}],
            duration_hours=2.0,
        )
        self.assertEqual(matches, [])

    def test_evaluator_writes_target_clustered_calibration_result(self):
        rng = np.random.default_rng(44)
        cadence_days = 0.5 / 24.0
        times = np.arange(0.0, 12.0, cadence_days)
        relative_flux = rng.normal(0.0, 0.0001, size=len(times))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            product_dir = root / "TIC_100001"
            product_dir.mkdir()
            product_path = product_dir / "sector1_processed.csv"
            pd.DataFrame({
                "time": times,
                "relative_flux": relative_flux,
                "usable_for_initial_analysis": True,
            }).to_csv(product_path, index=False)
            manifest_path = root / "processed_cohort_manifest.json"
            manifest_path.write_text(json.dumps({
                "schema_version": "1.0",
                "cohort_id": "SYNTHETIC-TIARA-TEST",
                "observations": [{
                    "target_id": "TIC 100001",
                    "processed_files": ["TIC_100001/sector1_processed.csv"],
                    "source_products": [{
                        "processed_path": "TIC_100001/sector1_processed.csv",
                        "median_cadence_days": cadence_days,
                        "sector_id": "1",
                        "mast_product_metadata": {
                            "cdpp_2h_ppm": 100.0,
                            "crowdsap_fraction": 0.95,
                            "flux_field": "PDCSAP_FLUX",
                            "flux_semantics_verified": True,
                        },
                    }],
                }],
            }))
            output_path = root / "results.json"
            result = evaluate_tess_tiara_transfer(
                [str(manifest_path)],
                output_path=str(output_path),
                trials_per_cell=2,
                seed=7,
                periods_days=(4.0,),
                depths_ppm=(3000.0,),
                durations_hours=(4.0,),
                bootstrap_iterations=50,
            )
            self.assertTrue(output_path.is_file())
            self.assertEqual(result["target_count_with_usable_products"], 1)
            self.assertGreater(result["status_counts"]["evaluated"], 0)
            self.assertTrue(result["window_observation_probability_by_signal_cell"])
            self.assertTrue(
                0.0 <= result["window_observation_probability_by_signal_cell"][0]["window_observation_probability"] <= 1.0
            )
            self.assertTrue(result["summary_by_observed_transit_count"])
            self.assertTrue(result["summary_by_event_pattern"])
            self.assertIn("threshold_7_3_brier_score", result["summary_by_event_pattern"][0])
            self.assertIn("threshold_7_3_brier_score", result["summary_by_observed_transit_count"][0])
            self.assertIn("threshold_20_brier_score", result["summary_by_observed_transit_count"][0])
            self.assertEqual(
                json.loads(output_path.read_text())["study_id"],
                "THE_UNSEEN_TESS_TIARA_TRANSFER_PILOT_V1",
            )


if __name__ == "__main__":
    unittest.main()
