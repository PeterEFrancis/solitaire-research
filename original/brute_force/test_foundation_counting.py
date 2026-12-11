"""Independent small-instance checks of the exact braid/foundation counts."""

from itertools import permutations
import math
import unittest

from brute_force.foundation_counting import (
    bounded_partitions,
    braid_count,
    decrements,
    foundation_only_count,
)


def brute_braid_count(source, destination):
    """Enumerate final orders and check the precedence DAG independently."""
    size = sum(source)
    source_edges = []
    cursor = 0
    for height in source:
        source_edges.extend((index, index + 1) for index in range(cursor, cursor + height - 1))
        cursor += height
    accepted = 0
    for order in permutations(range(size)):
        edges = list(source_edges)
        cursor = 0
        for height in destination:
            edges.extend((order[index], order[index + 1]) for index in range(cursor, cursor + height - 1))
            cursor += height
        successors = [set() for _ in range(size)]
        indegrees = [0] * size
        for left, right in edges:
            if right not in successors[left]:
                successors[left].add(right)
                indegrees[right] += 1
        pending = [index for index in range(size) if indegrees[index] == 0]
        visited = 0
        while pending:
            card = pending.pop()
            visited += 1
            for next_card in successors[card]:
                indegrees[next_card] -= 1
                if indegrees[next_card] == 0:
                    pending.append(next_card)
        accepted += visited == size
    return accepted


def partitions(total, minimum=1):
    if total == 0:
        yield ()
    for first in range(minimum, total + 1):
        for tail in partitions(total - first, first):
            yield (first,) + tail


def brute_foundation_only_count(n, suits, tableau):
    """Try the actual foundation-only greedy procedure on every ordered deal."""
    accepted = 0
    size = n * suits
    for deal in permutations(range(size)):
        piles = []
        cursor = 0
        for height in tableau:
            piles.append(list(deal[cursor:cursor + height]))
            cursor += height
        reserve = set(deal[cursor:])
        foundations = [0] * suits
        changed = True
        while changed:
            changed = False
            for suit in range(suits):
                needed = suit * n + foundations[suit]
                if foundations[suit] == n:
                    continue
                if needed in reserve:
                    reserve.remove(needed)
                    foundations[suit] += 1
                    changed = True
                    continue
                for pile in piles:
                    if pile and pile[-1] == needed:
                        pile.pop()
                        foundations[suit] += 1
                        changed = True
                        break
        accepted += sum(foundations) == size
    return accepted


class FoundationCountingTests(unittest.TestCase):
    def test_braid_counts_agree_with_all_small_precedence_dags(self):
        for size in range(7):
            shapes = list(partitions(size))
            for index, source in enumerate(shapes):
                for destination in shapes[index:]:
                    with self.subTest(source=source, destination=destination):
                        self.assertEqual(braid_count(source, destination), brute_braid_count(source, destination))

    def test_published_two_by_two_sequence(self):
        expected = [2, 16, 128, 1156, 10952, 107584]
        self.assertEqual([braid_count((n, n), (n, n)) for n in range(1, 7)], expected)

    def test_other_published_braid_numbers(self):
        # de Ruiter (2012), sections 5.4 and 5.7, tables 22--23.
        examples = [
            ((4, 5), (3, 6), 2544),
            ((4, 5), (4, 5), 3316),
            ((1, 4, 5), (4, 6), 30072),
            ((3,) * 3, (3,) * 3, 64368),
            ((3,) * 4, (3,) * 4, 82616832),
            ((2,) * 5, (2,) * 5, 2620800),
        ]
        for source, destination, expected in examples:
            with self.subTest(source=source, destination=destination):
                self.assertEqual(braid_count(source, destination), expected)

    def test_singleton_elimination_matches_direct_recurrence(self):
        for n, suits, tableau in [(2, 2, (1, 2)), (3, 2, (1, 2, 3)), (2, 3, (1, 2))]:
            reserve = n * suits - sum(tableau)
            expected = braid_count(tableau + (1,) * reserve, (n,) * suits)
            result = foundation_only_count(n, suits, tableau)
            self.assertEqual(int(result["winning_ordered_deals"]), expected)

    def test_foundation_deal_count_matches_direct_game_enumeration(self):
        for n, suits, tableau in [(2, 2, (1, 2)), (3, 2, (1, 2, 3)), (2, 3, (1, 2)), (3, 2, (2, 2))]:
            with self.subTest(n=n, suits=suits, tableau=tableau):
                self.assertEqual(int(foundation_only_count(n, suits, tableau)["winning_ordered_deals"]), brute_foundation_only_count(n, suits, tableau))

    def test_symmetry_preserves_labeled_multiplicity(self):
        self.assertEqual(dict(decrements((2, 2), 1)), {(1, 2): 2})
        self.assertEqual(dict(decrements((2, 2), 2)), {(1, 1): 1})
        self.assertEqual(list(bounded_partitions(4, 2, 3)), [(1, 3), (2, 2)])

    def test_degenerate_shapes(self):
        self.assertEqual(braid_count((), ()), 1)
        self.assertEqual(braid_count((2,), (1,)), 0)
        self.assertEqual(int(foundation_only_count(2, 2, ())["winning_ordered_deals"]), math.factorial(4))
        with self.assertRaises(ValueError):
            braid_count((-1,), (-1,))


if __name__ == "__main__":
    unittest.main()
