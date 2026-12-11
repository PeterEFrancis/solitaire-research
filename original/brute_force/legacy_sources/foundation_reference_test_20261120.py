"""Check the independent positive recurrence and its resource guard."""

import unittest

from brute_force.foundation_reference import (
    PositiveBraidCounter,
    ReferenceLimitExceeded,
    verify_small,
)


class FoundationReferenceTests(unittest.TestCase):
    def test_both_independent_recursions_agree_on_all_small_shapes(self):
        result = verify_small()
        self.assertEqual(result["comparisons"], 420)
        self.assertTrue(result["state_guard_verified"])

    def test_destination_relabeling_retains_counted_assignments(self):
        expected = 30072  # de Ruiter (2012), section 5.7.
        for symmetry in (False, True):
            counter = PositiveBraidCounter(canonical_destinations=symmetry)
            self.assertEqual(counter.count((1, 4, 5), (4, 6)), expected)
            self.assertEqual(counter.count((5, 1, 4), (6, 4)), expected)

    def test_limited_reference_does_not_return_an_incomplete_count(self):
        counter = PositiveBraidCounter(max_states=1)
        with self.assertRaises(ReferenceLimitExceeded):
            counter.count((2, 2), (2, 2))


if __name__ == "__main__":
    unittest.main()
