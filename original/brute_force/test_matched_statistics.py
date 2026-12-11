from fractions import Fraction
from itertools import combinations
import math
import unittest

from brute_force.matched_statistics import (
    audited_interval,
    clopper_pearson_range,
    hypergeom_cdf_numerator,
    hypergeom_interval,
    hypergeom_upper,
    pooled_audited_interval,
)


class MatchedStatisticsTests(unittest.TestCase):
    def test_hypergeometric_kernel_matches_all_labeled_small_audits(self):
        for population in range(1, 10):
            for sample in range(population + 1):
                audits = tuple(combinations(range(population), sample))
                for true in range(population + 1):
                    counts = [sum(index < true for index in audit) for audit in audits]
                    for observed in range(sample + 1):
                        numerator, denominator = hypergeom_cdf_numerator(population, true, sample, observed)
                        self.assertEqual(Fraction(numerator, denominator), Fraction(sum(count <= observed for count in counts), len(counts)))

    def test_exact_population_upper_bound_has_claimed_coverage(self):
        alpha = Fraction(1, 10)
        population, sample = 12, 5
        for true in range(population + 1):
            failure = Fraction()
            for observed in range(max(0, sample - population + true), min(true, sample) + 1):
                upper = hypergeom_upper(population, sample, observed, alpha)
                probability = Fraction(math.comb(true, observed) * math.comb(population - true, sample - observed), math.comb(population, sample))
                if true > upper:
                    failure += probability
            self.assertLessEqual(failure, alpha)

    def test_full_population_audit_has_no_remaining_label_uncertainty(self):
        self.assertEqual(hypergeom_interval(12, 12, 3, 3), (3, 3))
        self.assertEqual(hypergeom_interval(12, 12, 3, 5), (3, 5))
        self.assertEqual(hypergeom_interval(12, 0, 0, 0), (0, 12))

    def test_unknown_audit_labels_widen_the_interval(self):
        certain = audited_interval(100, 80, 1, 9, 0)
        incomplete = audited_interval(100, 80, 1, 8, 1)
        self.assertEqual(certain["winnability_interval"][0], incomplete["winnability_interval"][0])
        self.assertGreaterEqual(incomplete["winnability_interval"][1], certain["winnability_interval"][1])

    def test_clopper_pearson_boundary_cases(self):
        low, high = clopper_pearson_range(0, 0, 1, .05)
        self.assertEqual(low, 0)
        self.assertGreaterEqual(high, .975)
        low, high = clopper_pearson_range(1, 1, 1, .05)
        self.assertLessEqual(low, .025)
        self.assertEqual(high, 1)
        self.assertEqual(clopper_pearson_range(0, 1, 1, .05), (0.0, 1.0))

    def test_invalid_audit_cannot_create_false_precision(self):
        with self.assertRaises(ValueError):
            audited_interval(100, 99, 0, 2, 0)
        with self.assertRaises(ValueError):
            hypergeom_upper(10, 11, 0)
        with self.assertRaises(ValueError):
            clopper_pearson_range(8, 7, 10)

    def test_published_unknowns_are_not_mixed_into_the_fresh_audit(self):
        result = pooled_audited_interval(10, 5, 0, 5, 0,
                                        baseline_deals=6, baseline_known_wins=3, baseline_known_losses=2)
        self.assertEqual(result["deals"], 16)
        self.assertEqual(result["audit_population"], 5)
        self.assertEqual(result["missed_wins_count_interval"], [0, 0])
        self.assertEqual(result["complete_sample_win_count_interval"], [8, 9])
        self.assertEqual(result["winnability_interval"], list(clopper_pearson_range(8, 9, 16)))


if __name__ == "__main__":
    unittest.main()
