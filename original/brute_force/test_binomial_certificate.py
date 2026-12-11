from fractions import Fraction
import math
import unittest

from brute_force.binomial_certificate import binomial_tail_upper


class BinomialCertificateTests(unittest.TestCase):
    def test_directed_bounds_enclose_every_exact_small_binomial_tail(self):
        for n in range(13):
            for numerator, denominator in [(0, 1), (1, 7), (1, 2), (6, 7), (1, 1)]:
                p = Fraction(numerator, denominator)
                for observed in range(n + 1):
                    for upper in (False, True):
                        terms = range(observed, n + 1) if upper else range(observed + 1)
                        exact = sum((math.comb(n, k) * p**k * (1 - p)**(n - k) for k in terms), Fraction())
                        certificate = binomial_tail_upper(n, observed, numerator, denominator, upper=upper)
                        self.assertGreaterEqual(certificate, exact)
                        self.assertLessEqual(certificate - exact, Fraction(1, 10**50))

    def test_certifies_large_sampling_endpoint(self):
        # This endpoint is deliberately below a numerical 96% lower bound.
        upper = binomial_tail_upper(2_000_000, 1_638_800, 818840598405, 10**12, upper=True)
        self.assertLess(upper, Fraction(1, 50))


if __name__ == "__main__":
    unittest.main()
