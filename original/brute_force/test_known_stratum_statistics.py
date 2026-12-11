from fractions import Fraction
import math
import unittest

from brute_force.known_stratum_statistics import TYPE_I_MASS, known_loss_interval


class KnownStratumStatisticsTests(unittest.TestCase):
    def test_exact_conditional_coverage_for_every_small_sample_stratum_size(self):
        # Check the actual coverage distribution, including empty complements.
        # The stratum size may be random; coverage holds at EACH fixed size.
        alpha = Fraction(1, 5)
        mass = Fraction(1, 4)
        for n0 in range(7):
            for q in (Fraction(1, 7), Fraction(1, 2), Fraction(6, 7)):
                p = (1 - mass) * q
                failure = Fraction()
                for wins in range(n0 + 1):
                    result = known_loss_interval(8, 8 - n0, wins, wins,
                                                 known_loss_mass=mass, confidence=.8)
                    lower, upper = map(Fraction, result["winnability_interval"])
                    if not lower <= p <= upper:
                        failure += math.comb(n0, wins) * q**wins * (1 - q)**(n0 - wins)
                self.assertLessEqual(failure, alpha)

    def test_unresolved_count_envelope_contains_every_completion(self):
        result = known_loss_interval(30, 3, 20, 24)
        for wins in range(20, 25):
            point = known_loss_interval(30, 3, wins, wins)
            self.assertLessEqual(result["winnability_interval"][0], point["winnability_interval"][0])
            self.assertGreaterEqual(result["winnability_interval"][1], point["winnability_interval"][1])

    def test_scaling_rounds_outward_relative_to_exact_rationals(self):
        result = known_loss_interval(100, 1, 81, 82)
        exact_lower, exact_upper = map(Fraction, result["scaled_endpoint_rationals"])
        lower, upper = map(Fraction, result["winnability_interval"])
        self.assertLessEqual(lower, exact_lower)
        self.assertGreaterEqual(upper, exact_upper)
        self.assertEqual(Fraction(result["known_loss_probability_exact"]), TYPE_I_MASS)
        self.assertLessEqual(result["conditional_endpoint_certificates"]["lower"]["tail_probability_upper_bound"], .025)
        self.assertLessEqual(result["conditional_endpoint_certificates"]["upper"]["tail_probability_upper_bound"], .025)

    def test_rejects_impossible_counts_and_nonexact_mass(self):
        for args in ((10, 2, 8, 9), (10, 11, 0, 0), (10, 1, 9, 8), (10, -1, 0, 0)):
            with self.assertRaises(ValueError):
                known_loss_interval(*args)
        with self.assertRaises(ValueError):
            known_loss_interval(10, 1, 5, 5, known_loss_mass=.1)
        with self.assertRaises(ValueError):
            known_loss_interval(10, 1, 5, 5, known_loss_mass=Fraction(1))


if __name__ == "__main__":
    unittest.main()
