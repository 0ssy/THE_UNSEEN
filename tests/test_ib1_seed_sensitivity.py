"""Input validation tests for the multi-seed IB1 robustness evaluator."""

import unittest

from unseen.evaluate_ib1_seed_sensitivity import evaluate_seed_sensitivity


class IB1SeedSensitivityTests(unittest.TestCase):
    def test_requires_multiple_unique_seeds(self):
        with self.assertRaisesRegex(ValueError, "At least two"):
            evaluate_seed_sensitivity(profile_path="unused", seeds=[1])
        with self.assertRaisesRegex(ValueError, "unique"):
            evaluate_seed_sensitivity(profile_path="unused", seeds=[1, 1])

    def test_requires_positive_family_size(self):
        with self.assertRaisesRegex(ValueError, "per_family"):
            evaluate_seed_sensitivity(profile_path="unused", seeds=[1, 2], per_family=0)


if __name__ == "__main__":
    unittest.main()
