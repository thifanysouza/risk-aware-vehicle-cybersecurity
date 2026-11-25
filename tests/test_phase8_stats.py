import unittest

from reproduction.phase8 import stats


class RelativeReductionTests(unittest.TestCase):
    def test_basic(self):
        self.assertAlmostEqual(stats.relative_reduction(4.0, 3.0), 25.0)
        self.assertAlmostEqual(stats.relative_reduction(2.0, 2.0), 0.0)
        self.assertIsNone(stats.relative_reduction(0.0, 1.0))

    def test_absolute_difference_is_not_relative(self):
        self.assertAlmostEqual(stats.relative_reduction(1.0, 0.5), 50.0)
        self.assertAlmostEqual(stats.relative_reduction(10.0, 9.5), 5.0)


class PairedContrastTests(unittest.TestCase):
    def test_pairs_preserved(self):
        absolute, relative = stats.paired_contrast([4.0, 2.0, 1.0], [3.0, 2.0, 0.5])
        self.assertEqual(absolute, [-1.0, 0.0, -0.5])
        self.assertAlmostEqual(relative[0], 25.0)
        self.assertAlmostEqual(relative[1], 0.0)

    def test_length_mismatch(self):
        with self.assertRaises(ValueError):
            stats.paired_contrast([1.0], [1.0, 2.0])

    def test_zero_reference_is_omitted(self):
        _, relative = stats.paired_contrast([0.0, 2.0], [1.0, 1.0])
        self.assertEqual(len(relative), 1)


class BootstrapTests(unittest.TestCase):
    def test_deterministic_and_ordered(self):
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        first = stats.bootstrap_mean_ci(values, seed=7, samples=500)
        second = stats.bootstrap_mean_ci(values, seed=7, samples=500)
        self.assertEqual(first, second)
        self.assertLess(first[0], first[1])
        self.assertTrue(first[0] <= 3.0 <= first[1])

    def test_requires_values(self):
        with self.assertRaises(ValueError):
            stats.bootstrap_mean_ci([], seed=1, samples=10)


class SummaryTests(unittest.TestCase):
    def test_summary(self):
        result = stats.summarize([1.0, 3.0, 2.0])
        self.assertEqual(result["n"], 3)
        self.assertAlmostEqual(result["mean"], 2.0)
        self.assertAlmostEqual(result["median"], 2.0)
        self.assertEqual(result["min"], 1.0)
        self.assertEqual(result["max"], 3.0)

    def test_empty(self):
        self.assertIsNone(stats.summarize([None, None]))


if __name__ == "__main__":
    unittest.main()
