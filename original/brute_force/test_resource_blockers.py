from fractions import Fraction
import math
import unittest
from unittest.mock import patch

from brute_force.blocker_counting import BlockerEvent
import brute_force.resource_blockers as counting
from brute_force.resource_blockers import ResourceEvent, event_holds, event_intersection, first_sum_closed_form, resource_events
from brute_force.solvability import ExactSolver, build_initial_state
from solitaire.game import DeckConfig


class ResourceBlockerTests(unittest.TestCase):
    def test_first_sum_matches_independent_closed_form(self):
        total = sum((event_intersection((event,)) for event in resource_events()), Fraction())
        self.assertEqual(total, first_sum_closed_form())
        self.assertEqual(total, Fraction(1529396, 877961175))

    def test_no_overlap_with_single_target_locks_or_same_pair_twins(self):
        resource = ResourceEvent(((0, 7), (2, 7)))
        for prior in (BlockerEvent(((0, 7),)), BlockerEvent(((2, 7),)), BlockerEvent(resource.targets)):
            self.assertEqual(event_intersection((resource, prior)), 0)

    def test_marginal_and_joint_counts_match_direct_specific_card_counts(self):
        resource = ResourceEvent(((0, 2), (2, 2)))
        other_resource = ResourceEvent(((1, 2), (3, 2)))
        one_pile = (((4, 3), (4, 4)), ((4, 4), (4, 3)))
        two_piles = one_pile + (((5, 3), (5, 4)), ((5, 4), (5, 3)))
        cases = (
            # Two target orientations, two choices of buried support, 3!
            # orders for the three buried cards, and 47 external slots.
            ({"resource": one_pile}, (resource,), Fraction(2 * 2 * math.factorial(3) * 47, math.perm(52, 6))),
            # Two separate five-position locks: eight target placements,
            # four support choices, two 3! buried orders, 42P2 exteriors.
            ({"resource": two_piles}, (resource, other_resource), Fraction(8 * 4 * math.factorial(3) ** 2 * math.perm(42, 2), math.perm(52, 12))),
            # A disjoint three-deep single lock consumes three further
            # specific buried cards, leaving 43 slots for the exterior.
            ({"resource": one_pile, "single": (((3, 3),),)}, (resource, BlockerEvent(((1, 2),))), Fraction(2 * 2 * math.factorial(3) ** 2 * 43, math.perm(52, 10))),
            # The single target is itself the resource's external support,
            # so it is observed only once; two lower-suit cards are choices.
            ({"resource": one_pile, "single": (((3, 3),),)}, (resource, BlockerEvent(((1, 3),))), Fraction(144, math.perm(52, 9))),
            # The external support can fill the single's foundation-lower
            # slot, or lie outside all nine fixed/region slots. This checks
            # different observed-position totals within one intersection.
            ({"resource": one_pile, "single": (((3, 3),),)}, (resource, BlockerEvent(((1, 4),))), Fraction(72, math.perm(52, 9)) + Fraction(12384, math.perm(52, 10))),
            # Twin region has exactly four specific cards in four slots.
            ({"resource": one_pile, "twin": (((2, 2), (3, 2)), ((3, 2), (2, 2)))}, (resource, BlockerEvent(((1, 2), (3, 2)))), Fraction(4 * 2 * math.factorial(3) * math.factorial(4) * 41, math.perm(52, 12))),
        )
        original = counting._placements
        for placements, events, expected in cases:
            counting.geometry_counts.cache_clear()
            counting._constraint_count.cache_clear()
            counting.event_intersection.cache_clear()
            try:
                with patch.object(counting, "_placements", lambda kind: placements.get(kind, original(kind))):
                    self.assertEqual(event_intersection(events), expected)
            finally:
                counting.geometry_counts.cache_clear()
                counting._constraint_count.cache_clear()
                counting.event_intersection.cache_clear()

    def test_resource_witness_is_losing_without_single_target_blockers(self):
        critical = ((0, 1), (2, 1), (1, 3), (2, 2), (0, 2))
        external = (3, 3)
        remaining = tuple((suit, rank) for suit in range(4) for rank in range(1, 5) if (suit, rank) not in critical and (suit, rank) != external)
        front = (external,) + remaining[:9]
        tableau = (front[:1], front[1:3], front[3:6], front[6:10], critical)
        event = ResourceEvent(((0, 2), (2, 2)))
        self.assertTrue(event_holds(event, tableau))
        from brute_force.blocker_counting import event_holds as other_event_holds
        self.assertFalse(other_event_holds(BlockerEvent(((0, 2),)), tableau))
        self.assertFalse(other_event_holds(BlockerEvent(((2, 2),)), tableau))
        dealt = tuple(suit * 4 + rank - 1 for pile in tableau for suit, rank in pile)
        dealt += tuple(card for card in range(16) if card not in dealt)
        self.assertFalse(ExactSolver().is_solvable(build_initial_state(dealt, DeckConfig(n=4, k=2, t=5))))


if __name__ == "__main__":
    unittest.main()
