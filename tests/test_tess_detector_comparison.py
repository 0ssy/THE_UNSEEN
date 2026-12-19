import unittest
from unittest.mock import patch
import numpy as np

from unseen.tess_detector_comparison import run_tls, _stable_seed


class DetectorComparisonTests(unittest.TestCase):
    def test_stable_seed_is_reproducible_and_keyed(self):
        self.assertEqual(_stable_seed(17, "target-a"), _stable_seed(17, "target-a"))
        self.assertNotEqual(_stable_seed(17, "target-a"), _stable_seed(17, "target-b"))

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

        class FakeModel:
            def __init__(self, time, flux, verbose=False):
                self.time = time
                self.flux = flux

            def power(self, **kwargs):
                self.kwargs = kwargs
                return FakeResult()

        with patch("transitleastsquares.transitleastsquares", FakeModel, create=True):
            # The module is optional; inject a lightweight test module.
            import sys
            from types import ModuleType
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
        self.assertEqual(result["duration_hours"], 1.92)
        self.assertEqual(result["sde"], 12.0)


if __name__ == "__main__":
    unittest.main()
