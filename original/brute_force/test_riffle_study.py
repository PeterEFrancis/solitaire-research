"""Independent checks of the shuffle distribution and physical dealing order."""

from collections import Counter
from itertools import combinations, permutations
from math import comb
import json
from pathlib import Path
import random
import tempfile
import unittest

from brute_force.riffle_study import (
    new_deck,
    physical_deal,
    riffle,
    riffle_from_bits,
    sample_deck,
    summarize,
    load_records,
)


def cut_and_interleave_counts(size):
    """Count cut/merge choices, without using the implementation's bit decoder.

    A cut at k has probability C(size,k)/2**size, and each of its C(size,k)
    order-preserving interleavings has equal conditional probability. Each
    enumerated choice therefore contributes one unit of mass out of 2**size.
    """
    counts = Counter()
    for cut in range(size + 1):
        for left_positions in combinations(range(size), cut):
            left_positions = set(left_positions)
            left = iter(range(cut))
            right = iter(range(cut, size))
            result = tuple(next(left) if index in left_positions else next(right)
                           for index in range(size))
            counts[result] += 1
    return counts


def forward_gsr_mass_numerator(permutation):
    """Bayer--Diaconis's a=2 formula, denominator 2**len(permutation).

    For an output deck permutation, rising sequences are one plus descents
    of the inverse permutation, not descents of the output deck itself.
    """
    size = len(permutation)
    inverse = [permutation.index(card) for card in range(size)]
    rising = 1 + sum(left > right for left, right in zip(inverse, inverse[1:]))
    top = 2 + size - rising
    return comb(top, size) if top >= size else 0


class RiffleStudyTests(unittest.TestCase):
    def test_exact_small_deck_distribution_matches_independent_cut_merge(self):
        for size in (1, 2, 4, 5):
            with self.subTest(size=size):
                deck = tuple(range(size))
                observed = Counter(tuple(riffle_from_bits(deck, bits))
                                   for bits in range(1 << size))
                self.assertEqual(observed, cut_and_interleave_counts(size))
                self.assertEqual(sum(observed.values()), 1 << size)

    def test_exact_distribution_is_forward_rather_than_inverse_gsr(self):
        for size in (4, 5):
            with self.subTest(size=size):
                deck = tuple(range(size))
                observed = Counter(tuple(riffle_from_bits(deck, bits))
                                   for bits in range(1 << size))
                for output in permutations(deck):
                    self.assertEqual(observed[output], forward_gsr_mass_numerator(output), output)
        observed = Counter(tuple(riffle_from_bits(tuple(range(4)), bits))
                           for bits in range(16))
        self.assertEqual(len(observed), 12)
        self.assertEqual(observed[(0, 1, 2, 3)], 5)
        self.assertEqual(observed[(0, 2, 1, 3)], 1)
        self.assertEqual(observed[(1, 3, 0, 2)], 0)
        self.assertEqual(observed[(2, 0, 3, 1)], 1)

    def test_bits_choose_packet_and_preserve_card_labels(self):
        deck = (41, 8, 23, 2, 49, 16)
        # Output chooses L,R,R,L,R,L after cutting the first three cards.
        self.assertEqual(tuple(riffle_from_bits(deck, 0b101001)),
                         (41, 2, 49, 8, 16, 23))
        self.assertEqual(tuple(riffle_from_bits(deck, 0)), deck)
        self.assertEqual(tuple(riffle_from_bits(deck, (1 << len(deck)) - 1)), deck)

    def test_seeded_shuffles_preserve_all_cards_and_are_reproducible(self):
        first, second = random.Random(20261210), random.Random(20261210)
        start = new_deck()
        deck = start
        repeated = start
        for _ in range(10):
            deck = tuple(riffle(deck, first))
            repeated = tuple(riffle(repeated, second))
            self.assertEqual(deck, repeated)
            self.assertEqual(sorted(deck), list(range(52)))
        self.assertEqual(start, new_deck())

    def test_starting_orders_have_each_card_exactly_once(self):
        self.assertEqual(new_deck(), new_deck(order="mirrored"))
        self.assertEqual(tuple(new_deck(order="suit-major")), tuple(range(52)))
        self.assertEqual(sorted(new_deck()), list(range(52)))

    def test_physical_deal_runs_across_rows_and_preserves_stock_draw_order(self):
        expected_piles = (
            (0,),
            (1, 7),
            (2, 8, 13),
            (3, 9, 14, 18),
            (4, 10, 15, 19, 22),
            (5, 11, 16, 20, 23, 25),
            (6, 12, 17, 21, 24, 26, 27),
        )
        expected = tuple(card for pile in expected_piles for card in pile) + tuple(range(28, 52))
        self.assertEqual(tuple(physical_deal(tuple(range(52)))), expected)

    def test_sample_identity_reproduces_deck_independent_of_scheduling(self):
        identities = ((1, 0), (1, 1), (2, 0), (10, 42))
        forward = {(n, i): sample_deck(n, i, 2026121001, "mirrored") for n, i in identities}
        backward = {(n, i): sample_deck(n, i, 2026121001, "mirrored") for n, i in reversed(identities)}
        self.assertEqual(forward, backward)
        self.assertEqual(len(set(forward.values())), len(identities))
        self.assertEqual(sample_deck(0, 0, 1, "mirrored"), new_deck())

    def test_single_unshuffled_deck_is_exact_with_zero_sampling_error(self):
        for verdict, expected in (("win", 1.0), ("loss", 0.0)):
            with self.subTest(verdict=verdict):
                row = summarize({(0, 0): {"verdict": verdict}}, 10_000)[0]
                self.assertEqual(row["sample_size"], 1)
                self.assertEqual(row["target_sample_size"], 1)
                self.assertTrue(row["exact_single_deck"])
                self.assertEqual(row["solvability_estimate"], expected)
                self.assertEqual(row["one_sigma"], 0.0)
                self.assertEqual(row["maximum_one_sigma"], 0.0)

    def test_settled_sample_uses_binomial_standard_error_of_proportion(self):
        records = {(4, i): {"verdict": "win" if i < 60 else "loss"} for i in range(100)}
        row = summarize(records, 10_000)[4]
        self.assertEqual(row["sample_size"], 100)
        self.assertEqual(row["target_sample_size"], 10_000)
        self.assertEqual(row["solvability_estimate"], .6)
        self.assertAlmostEqual(row["one_sigma"], (0.6 * 0.4 / 100) ** .5)
        self.assertEqual(row["sample_lower_bound"], .6)
        self.assertEqual(row["sample_upper_bound"], .6)
        self.assertFalse(row["exact_single_deck"])

    def test_unknowns_remain_in_denominator_and_prevent_point_estimate(self):
        records = {(3, i): {"verdict": "win" if i < 60 else "loss" if i < 80 else "unknown"}
                   for i in range(100)}
        row = summarize(records, 10_000)[3]
        self.assertEqual((row["wins"], row["losses"], row["unresolved"]), (60, 20, 20))
        self.assertEqual(row["sample_size"], 100)
        self.assertEqual(row["sample_lower_bound"], .6)
        self.assertEqual(row["sample_upper_bound"], .8)
        self.assertIsNone(row["solvability_estimate"])
        self.assertIsNone(row["one_sigma"])
        self.assertAlmostEqual(row["maximum_one_sigma"], (0.6 * 0.4 / 100) ** .5)

    def test_uncertainty_bound_includes_half_when_interval_crosses_half(self):
        records = {(7, i): {"verdict": "win" if i < 20 else "loss" if i < 40 else "unknown"}
                   for i in range(100)}
        rows = summarize(records, 10_000)
        row = rows[7]
        self.assertEqual(row["sample_lower_bound"], .2)
        self.assertEqual(row["sample_upper_bound"], .8)
        self.assertEqual(row["maximum_one_sigma"], .05)
        self.assertEqual(rows[8]["sample_size"], 0)
        self.assertIsNone(rows[8]["solvability_estimate"])
        self.assertIsNone(rows[8]["one_sigma"])

    def test_metadata_loading_preserves_latest_sample_status_and_deal(self):
        rows = [
            {"shuffles": 2, "index": 7, "deck": [1, 0], "deal": [0, 1],
             "verdict": "unknown", "raw": {"verdict": "loss", "moves": [[1, 2, 3]]}},
            {"shuffles": 2, "index": 7, "deck": [1, 0], "deal": [0, 1],
             "verdict": "win", "raw": {"verdict": "win", "moves": [[2, 3, 4]]}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outcomes.jsonl"
            path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
            detailed = load_records(path)
            metadata = load_records(path, include_details=False)
        self.assertEqual(list(detailed), list(metadata))
        for key in detailed:
            self.assertEqual({k:v for k,v in detailed[key].items() if k != "raw"}, metadata[key])
        self.assertEqual(metadata[(2,7)]["verdict"], "win")

    def test_history_rejects_conflicting_definitive_results(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outcomes.jsonl"
            path.write_text("\n".join(json.dumps({"shuffles": 1, "index": 0, "verdict": label})
                                      for label in ("win", "loss")) + "\n")
            with self.assertRaisesRegex(ValueError, "contradictory"):
                load_records(path)


if __name__ == "__main__":
    unittest.main()
