import unittest
import sys
from types import ModuleType
from unittest.mock import patch
import numpy as np

from unseen.tess_detector_comparison import run_tls, _stable_seed, _robustness_variants


class DetectorComparisonTests(unittest.TestCase):
    def test_stable_seed_is_reproducible_and_keyed(self):
        self.assertEqual(_stable_seed(17, "target-a"), _stable_seed(17, "target-a"))
        self.assertNotEqual(_stable_seed(17, "target-a"), _stable_seed(17, "target-b"))

    def test_robustness_variants_are_deterministic_and_preserve_scope(self):
        time = np.linspace(0.0, 27.0, 2000)
        flux = 0.001 * np.sin(time * 2.0)
        first = _robustness_variants(time, flux, seed=5, key="TIC 1")
        second = _robustness_variants(time, flux, seed=5, key="TIC 1")
        self.assertEqual([item["name"] for item in first], [item["name"] for item in second])
        self.assertEqual(first[0]["usable_cadences"], second[0]["usable_cadences"])
        self.assertGreater(first[0]["usable_cadences"], 1500)
        self.assertLess(first[0]["usable_cadences"], 1700)
        self.assertTrue(any(item["name"] == "central_observation_gap" for item in first))
        self.assertTrue(any(item["name"] == "first_half_baseline" for item in first))
        self.assertTrue(any(item["name"] == "added_white_noise_one_sigma" for item in first))

    def test_tls_rejects_too_few_cadences_before_import(self):
        with self.assertRaisesRegex(ValueError, "100 finite usable cadences"):
            run_tls(
                np.arange(20, dtype=float),
                np.zeros(20),
                min_period_days=1,
                max_period_days=10,
            )

    def test_tls_reports_documented_result_fields(self):
        class FakeResult:
            period = 2.0
            duration = 0.08
            depth = 0.002
            T0 = 100.5
            SDE = 12.0
            SDE_raw = 11.0
            periods = np.linspace(1.0, 10.0, 200)

        class FakeModel:
            def __init__(self, time, flux, verbose=False):
                self.time = time
                self.flux = flux

            def power(self, **kwargs):
                self.kwargs = kwargs
                return FakeResult()

        fake_module = ModuleType("transitleastsquares")
        fake_module.transitleastsquares = FakeModel
        with patch.dict(sys.modules, {"transitleastsquares": fake_module}):
            result = run_tls(
                np.linspace(0, 30, 300),
                np.zeros(300),
                min_period_days=1,
                max_period_days=10,
            )
        self.assertEqual(result["period_days"], 2.0)
        self.assertAlmostEqual(result["duration_hours"], 1.92)
        self.assertEqual(result["sde"], 12.0)


if __name__ == "__main__":
    unittest.main()
