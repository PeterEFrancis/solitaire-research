from fractions import Fraction
from itertools import permutations
import math
import unittest
from unittest.mock import patch

import brute_force.blocker_counting as counting

from brute_force.blocker_counting import (
    BlockerEvent,
    POSITIONS,
    _fill_required,
    bonferroni_components,
    event_holds,
    event_intersection,
)
from brute_force.solvability import ExactSolver, build_initial_state
from solitaire.game import DeckConfig
from brute_force.standard_bounds import blocker_events as position_events, count_blocker_event_pair


class BlockerCountingTests(unittest.TestCase):
    def test_single_family_reproduces_existing_bound(self):
        first, second = bonferroni_components(include_twin=False)
        self.assertEqual(first - second, Fraction(516163096789, 43703874396000))

    def test_twin_event_matches_independent_closed_form(self):
        for rank in (2, 7, 12):
            expected = Fraction()
            lower = rank - 1
            for left in POSITIONS:
                for right in POSITIONS:
                    if left[0] == right[0]:
                        continue
                    buried = left[1] + right[1]
                    rest = buried - 2
                    assignments = math.perm(buried, 2) * (
                        math.perm(48, rest)
                        - 2 * math.perm(48 - lower, rest)
                        + math.perm(48 - 2 * lower, rest)
                    )
                    expected += Fraction(assignments, math.perm(52, buried + 2))
            self.assertEqual(event_intersection((BlockerEvent(((0, rank), (2, rank))),)), expected)

    def test_region_assignment_kernel_against_labeled_brute_force(self):
        shape = (1, 1, 1)
        slots = (1, 2, 3)
        # The required card needs region 1 and is forbidden from region 2.
        cards = (("required", 2), ("a", 0), ("b", 0), ("c", 1), ("d", 2), ("e", 3))
        expected = 0
        for assignment in permutations(cards, 3):
            if not any(name == "required" for name, _ in assignment):
                continue
            if any(mask & forbid for mask, (_, forbid) in zip(slots, assignment)):
                continue
            if any(name == "required" and not mask & 1 for mask, (name, _) in zip(slots, assignment)):
                continue
            expected += 1
        self.assertEqual(_fill_required(shape, ((1, 2),), (2, 1, 1, 1)), expected)

    def test_intersection_is_symmetric_with_fixed_support_cards(self):
        left = BlockerEvent(((0, 7), (2, 7)))
        right = BlockerEvent(((1, 8), (3, 8)))
        self.assertEqual(event_intersection((left, right)), event_intersection((right, left)))

    def test_joint_single_count_matches_position_by_position_implementation(self):
        targets = ((0, 7), (1, 8))
        events = position_events()
        expected = Fraction()
        for left in (event for event in events if event[0] == targets[0]):
            for right in (event for event in events if event[0] == targets[1]):
                assignments, observed = count_blocker_event_pair(left, right)
                if assignments:
                    expected += Fraction(assignments, math.perm(52, observed))
        self.assertEqual(event_intersection(tuple(BlockerEvent((target,)) for target in targets)), expected)

    def test_joint_twin_counts_match_direct_restricted_position_counts(self):
        cases = (
            # Shared target, three slots below the single plus one below the
            # other twin. The single's two supports and ace permute in 3!
            # ways, while the other ace must occupy the remaining slot.
            (
                ((3, 3), (1, 1)),
                (BlockerEvent(((0, 2),)), BlockerEvent(((0, 2), (2, 2)))),
                Fraction(math.factorial(3), math.perm(52, 6)),
            ),
            # Four target placements permute in 4! ways. Each twin region
            # has four slots, all occupied by its two supports and two aces.
            (
                ((2, 2), (3, 2), (4, 2), (5, 2)),
                (BlockerEvent(((0, 2), (2, 2))), BlockerEvent(((1, 2), (3, 2)))),
                Fraction(math.factorial(4) ** 3, math.perm(52, 12)),
            ),
        )
        for positions, events, expected in cases:
            counting.geometry_counts.cache_clear()
            counting._constraint_count.cache_clear()
            counting.event_intersection.cache_clear()
            try:
                with patch.object(counting, "POSITIONS", positions):
                    self.assertEqual(event_intersection(events), expected)
            finally:
                counting.geometry_counts.cache_clear()
                counting._constraint_count.cache_clear()
                counting.event_intersection.cache_clear()

    def test_cross_column_lock_is_not_a_single_target_lock(self):
        tableau = (
            ((0, 4),),
            ((1, 4), (2, 4)),
            ((1, 3), (2, 1), (0, 2)),
            ((3, 3), (0, 1), (3, 4), (2, 2)),
        )
        twin = BlockerEvent(((0, 2), (2, 2)))
        self.assertTrue(event_holds(twin, tableau))
        self.assertFalse(event_holds(BlockerEvent(((0, 2),)), tableau))
        self.assertFalse(event_holds(BlockerEvent(((2, 2),)), tableau))
        dealt = tuple(suit * 4 + rank - 1 for pile in tableau for suit, rank in pile)
        dealt += tuple(card for card in range(16) if card not in dealt)
        self.assertFalse(ExactSolver().is_solvable(build_initial_state(dealt, DeckConfig(n=4, k=2))))

    def test_twin_family_excludes_targets_with_empty_buried_prefix(self):
        tableau = (((0, 2),), ((1, 3), (3, 3), (0, 1), (2, 1), (2, 2)))
        self.assertFalse(event_holds(BlockerEvent(((0, 2), (2, 2))), tableau))

    def test_full_deterministic_lower_bound(self):
        first, second = bonferroni_components()
        self.assertEqual(first - second, Fraction(6396327108137414005139723, 381884567897874705175512000))


if __name__ == "__main__":
    unittest.main()
