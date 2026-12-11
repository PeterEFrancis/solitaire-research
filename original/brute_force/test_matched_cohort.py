from array import array
import math
from pathlib import Path
import random
import sys
import tempfile
import unittest

from brute_force.matched_cohort import DEAL_SPACE, EntropyIntegers, generate_audit_priorities, rank_deal, unrank


class MatchedCohortTests(unittest.TestCase):
    def test_factoradic_bijection_roundtrips_boundaries_and_independent_permutations(self):
        rng = random.Random(2026112008)
        for rank in (0, 1, math.factorial(51), DEAL_SPACE - 1):
            self.assertEqual(rank_deal(unrank(rank)), rank)
        deal = list(range(52))
        for _ in range(1000):
            rng.shuffle(deal)
            self.assertEqual(unrank(rank_deal(deal)), deal)

    def test_entropy_priority_file_contains_every_priority_once(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "priorities.u32"
            generate_audit_priorities(1000, path)
            priorities = array("I")
            priorities.frombytes(path.read_bytes())
            if sys.byteorder != "little":
                priorities.byteswap()
            self.assertEqual(sorted(priorities), list(range(1000)))

    def test_unbiased_integer_draws_are_in_range(self):
        entropy = EntropyIntegers()
        for bound in (1, 2, 3, 51, 52, 1000000):
            self.assertTrue(all(0 <= entropy.below(bound) < bound for _ in range(100)))

    def test_invalid_ranks_and_duplicate_cards_are_rejected(self):
        for rank in (-1, DEAL_SPACE, True):
            with self.assertRaises(ValueError):
                unrank(rank)
        with self.assertRaises(ValueError):
            rank_deal([0] * 52)


if __name__ == "__main__":
    unittest.main()
