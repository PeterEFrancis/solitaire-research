"""Primitive trace checks independent of Solvitaire's transition code."""

from copy import deepcopy
import unittest

from brute_force.solvitaire_adapter import (
    FOUNDATION_SUITS,
    _stock_path,
    deal_to_json,
    initial_piles,
    verify_trace,
)


def constructed_foundation_win():
    order = [suit * 13 + rank for rank in range(13) for suit in range(4)]
    deal = []
    source_for_card = {}
    cursor = 0
    for size in range(1, 8):
        chain = order[cursor:cursor + size]
        deal.extend(reversed(chain))
        source_for_card.update({card: size + 5 for card in chain})
        cursor += size
    stock_order = order[28:]
    for begin in range(0, 24, 3):
        deal.extend(reversed(stock_order[begin:begin + 3]))
    piles = initial_piles(deal)
    initial = deepcopy(piles)
    moves = []
    for card in order[:28]:
        source = source_for_card[card]
        destination = FOUNDATION_SUITS.index(card // 13)
        assert piles[source].pop() == card + 1
        reveal = bool(piles[source] and piles[source][-1] < 0)
        if reveal:
            piles[source][-1] *= -1
        piles[destination].append(card + 1)
        moves.append({"type": 0, "from": source, "to": destination, "count": 1, "reveal": reveal, "flip_waste": False})
    for index, card in enumerate(stock_order):
        count = 3 if index % 3 == 0 else 0
        for _ in range(count):
            piles[5].append(piles[4].pop())
        assert piles[5].pop() == card + 1
        destination = FOUNDATION_SUITS.index(card // 13)
        piles[destination].append(card + 1)
        moves.append({"type": 2, "from": 4, "to": destination, "count": count, "reveal": False, "flip_waste": False})
    return deal, {"status": "solved", "initial_piles": initial, "moves": moves, "final_piles": piles}


class SolvitaireAdapterTests(unittest.TestCase):
    def test_explicit_json_preserves_hidden_cards_and_draw_order(self):
        deal = list(range(52))
        converted = deal_to_json(deal)
        self.assertEqual(converted["tableau piles"][0], ["AC"])
        self.assertEqual(converted["tableau piles"][1], ["2c", "3C"])
        self.assertEqual(converted["stock"][0], "KH")
        self.assertEqual(converted["stock"][-1], "3S")
        self.assertEqual(initial_piles(deal)[7], [-2, 3])

    def test_stock_macro_expands_through_actual_draws_and_recycle(self):
        self.assertEqual(_stock_path([6, 5, 4, 3, 2, 1], [], [6, 5, 4], [1, 2, 3]), ["draw3"])
        self.assertEqual(_stock_path([6, 5, 4], [1, 2, 3], [6, 5, 4, 3, 2, 1], []), ["draw3", "recycle"])
        self.assertEqual(_stock_path([5, 4, 3, 2, 1], [], [], [1, 2, 3, 4, 5]), ["draw3", "draw3"])
        with self.assertRaises(ValueError):
            _stock_path([6, 5, 4, 3, 2, 1], [], [6, 5, 4, 3, 2], [1])

    def test_complete_foundation_certificate_is_accepted(self):
        deal, response = constructed_foundation_win()
        result = verify_trace(deal, response)
        self.assertTrue(result["independently_verified"])
        self.assertEqual(result["macro_moves"], 52)
        self.assertEqual(result["primitive_actions"]["draw3"], 8)

    def test_mutated_hidden_state_and_illegal_stock_draw_are_rejected(self):
        deal, response = constructed_foundation_win()
        mutation = deepcopy(response)
        mutation["initial_piles"][7][0] *= -1
        with self.assertRaises(ValueError):
            verify_trace(deal, mutation)
        mutation = deepcopy(response)
        mutation["moves"][28]["count"] = 1
        with self.assertRaises(ValueError):
            verify_trace(deal, mutation)


if __name__ == "__main__":
    unittest.main()
