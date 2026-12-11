from collections import deque
import unittest

from brute_force.matched_klondike import InvalidMove, MatchedKlondike, verify_win


def position(piles=None, hidden=None, foundations=None, waste=()):
    tableau = [[] for _ in range(7)]
    for index, cards in (piles or {}).items():
        tableau[index] = list(cards)
    exposed = [0] * 7
    for index, count in (hidden or {}).items():
        exposed[index] = count
    heights = list(foundations or [0] * 4)
    used = set(waste)
    for pile in tableau:
        used.update(pile)
    for suit, height in enumerate(heights):
        used.update(range(13 * suit, 13 * suit + height))
    stock = sorted(set(range(52)) - used)
    return MatchedKlondike.from_position(tableau, exposed, stock, waste, heights)


class MatchedKlondikeTests(unittest.TestCase):
    def test_initial_exposure_and_stock_order(self):
        state = MatchedKlondike(list(range(52)))
        self.assertEqual(state.tableau[2], [3, 4, 5])
        self.assertEqual(state.hidden, list(range(7)))
        state.apply((0, 0, 0))
        self.assertEqual(state.waste, [28, 29, 30])
        self.assertEqual(list(state.stock)[:3], [31, 32, 33])

    def test_recycle_preserves_draw_order_and_is_unlimited(self):
        state = MatchedKlondike(list(range(52)))
        for _ in range(10):
            for _ in range(8):
                state.apply((0, 0, 0))
            self.assertFalse(state.stock)
            self.assertEqual(state.waste, list(range(28, 52)))
            state.apply((0, 0, 0))
            self.assertEqual(list(state.stock), list(range(28, 52)))
            self.assertFalse(state.waste)

    def test_foundation_requires_next_rank_of_matching_suit(self):
        state = MatchedKlondike(list(range(52)))
        state.apply((5, 1, 0))
        with self.assertRaises(InvalidMove):
            state.apply((6, 1, 2))  # Three cannot skip Two.
        with self.assertRaises(InvalidMove):
            state.apply((6, 2, 2))  # Clubs cannot enter diamonds.
        self.assertEqual(state.foundations, [1, 0, 0, 0])

    def test_hidden_cards_cannot_be_moved(self):
        state = MatchedKlondike(list(range(52)))
        with self.assertRaises(InvalidMove):
            state.apply((6, 1, 1))

    def test_only_waste_top_can_move(self):
        state = position({0: [19]}, waste=(3, 5))
        with self.assertRaises(InvalidMove):
            state.apply((0, 5, 3))
        state.apply((0, 5, 5))
        self.assertEqual(state.tableau[0], [19, 5])
        self.assertEqual(state.waste, [3])

    def test_partial_packed_groups_are_allowed(self):
        state = position({0: [19, 5, 17], 1: [45]})
        state.apply((5, 6, 5))
        self.assertEqual(state.tableau[0], [19])
        self.assertEqual(state.tableau[1], [45, 5, 17])
        state.validate_position()

    def test_tableau_move_reveals_one_original_hidden_card(self):
        state = position({0: [19], 1: [0, 5]}, hidden={1: 1})
        state.apply((6, 5, 5))
        self.assertEqual(state.hidden[1], 0)
        state.apply((6, 1, 0))
        self.assertEqual(state.foundations[0], 1)

    def test_foundation_rollback_is_allowed(self):
        state = position({0: [15]}, foundations=[2, 0, 0, 0])
        state.apply((1, 5, 1))
        self.assertEqual(state.foundations[0], 1)
        self.assertEqual(state.tableau[0], [15, 1])
        state.apply((5, 1, 1))
        self.assertEqual(state.foundations[0], 2)
        state.validate_position()

    def test_only_kings_can_fill_empty_tableau(self):
        state = position({0: [12], 1: [11]})
        with self.assertRaises(InvalidMove):
            state.apply((6, 7, 11))
        state.apply((5, 7, 12))
        self.assertEqual(state.tableau[2], [12])

    def test_midgame_checks_every_card_and_exposed_sequence(self):
        with self.assertRaises(ValueError):
            MatchedKlondike.from_position([[]] * 7, [0] * 7, [], [], [0] * 4)
        with self.assertRaises(ValueError):
            position({0: [19, 4]})  # Five cannot build on Seven.

    def test_last_card_completes_a_physical_win(self):
        state = position({0: [12]}, foundations=[12, 13, 13, 13])
        state.apply((5, 1, 12))
        self.assertTrue(state.is_won())
        state.validate_position()
        with self.assertRaises(InvalidMove):
            state.apply((0, 0, 0))

    def test_incomplete_trace_is_never_accepted(self):
        with self.assertRaises(InvalidMove):
            verify_win(list(range(52)), [])
        with self.assertRaises(ValueError):
            MatchedKlondike([0] * 52)
        state = MatchedKlondike(list(range(52)))
        with self.assertRaises(InvalidMove):
            state.apply((True, 1, 0))


if __name__ == "__main__":
    unittest.main()
