from collections import deque
from dataclasses import replace
import random
import unittest

from brute_force.deadlock_closure import DeadlockClosure
from brute_force.published_klondike import solvitaire_deal
from brute_force.stock_aware_closure import StockAwareClosure


def actual_stock_tops(size, draw, removable):
    """Independent physical stock/waste graph, never early recycling."""
    initial = (tuple(range(size)), ())
    queue = deque((initial,))
    seen = {initial}
    tops = set()
    while queue:
        stock, waste = queue.popleft()
        next_states = []
        if stock:
            count = min(draw, len(stock))
            next_states.append((stock[count:], waste + stock[:count]))
        elif waste:
            next_states.append((waste, ()))
        if waste:
            tops.add(waste[-1])
            if waste[-1] in removable:
                next_states.append((stock, waste[:-1]))
        for state in next_states:
            if state not in seen:
                seen.add(state)
                queue.append(state)
    return tops


class StockAwareClosureTests(unittest.TestCase):
    def test_optimistic_availability_contains_every_actual_small_stock_state(self):
        # All allowed-departure sets; physical graph includes arbitrary draws,
        # waste pops and unlimited complete-stock recycles, including loops.
        for size in range(1, 9):
            for draw in (1, 2, 3, 4):
                for mask in range(1 << size):
                    departed = {i for i in range(size) if mask & (1 << i)}
                    optimistic = set()
                    for i in range(size):
                        before = sum(j in departed for j in range(i))
                        if ((i - draw + 1) % draw <= before
                                or all(j in departed for j in range(i + 1, size))
                                or i + 1 in departed):
                            optimistic.add(i)
                    self.assertTrue(actual_stock_tops(size, draw, departed) <= optimistic)

    def test_draw_one_reduces_to_existing_free_stock_closure(self):
        rng = random.Random(20261121)
        old, new = DeadlockClosure(), StockAwareClosure(draw_count=1)
        deal = list(range(52))
        for _ in range(2000):
            rng.shuffle(deal)
            expected = old.analyze(deal)
            actual = new.analyze(deal)
            self.assertEqual(actual.exposed_mask, expected.exposed_mask)
            if actual.foundation_mask != new.full:
                self.assertTrue(new.verify_certificate(deal, actual))

    def test_stock_order_can_refute_an_otherwise_open_small_deal(self):
        deal = [4, 7, 10, 8, 2, 11, 9, 3, 5, 6, 0, 1]
        ordered = StockAwareClosure(ranks=3, heights=(1, 2, 3), draw_count=3)
        free = StockAwareClosure(ranks=3, heights=(1, 2, 3), draw_count=1)
        certificate = ordered.analyze(deal)
        self.assertNotEqual(certificate.foundation_mask, ordered.full)
        self.assertTrue(ordered.verify_certificate(deal, certificate))
        self.assertFalse(free.certifies_loss(deal))

    def test_essential_rollback_wins_are_never_refuted(self):
        closure = StockAwareClosure()
        # Independently replayed full-game certificates exist for both seeds.
        for seed in (82, 108, 235342, 273976, 372159, 470465, 537274,
                     575541, 643687, 690353, 913154, 956469, 960523):
            self.assertFalse(closure.certifies_loss(solvitaire_deal(seed)))

    def test_certificate_verifier_rejects_missing_mandatory_facts(self):
        closure = StockAwareClosure()
        deal = solvitaire_deal(402080)
        certificate = closure.analyze(deal)
        self.assertTrue(closure.verify_certificate(deal, certificate))
        # Initial top tableau card must always be exposed.
        bad = replace(certificate, exposed_mask=certificate.exposed_mask & ~(1 << deal[0]))
        self.assertFalse(closure.verify_certificate(deal, bad))
        self.assertFalse(closure.verify_certificate(deal, replace(certificate, foundation_mask=closure.full)))
        self.assertFalse(closure.verify_certificate(deal, replace(certificate, departed_mask=-1)))


if __name__ == "__main__":
    unittest.main()
