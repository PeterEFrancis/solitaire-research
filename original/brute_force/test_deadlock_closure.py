from itertools import permutations
from pathlib import Path
import random
import unittest

from solitaire.game import DeckConfig

from brute_force.deadlock_closure import DeadlockClosure
from brute_force.solvability import (
    ExactSolver,
    SolvabilityDataset,
    build_initial_state,
)


class DeadlockClosureTests(unittest.TestCase):
    def test_known_easy_deal_is_not_claimed_unwinnable(self):
        classifier = DeadlockClosure()
        self.assertFalse(classifier.certifies_loss(tuple(range(52))))

    def test_single_pile_deadlock_is_detected_and_verifiable(self):
        classifier = DeadlockClosure(DeckConfig(n=3, k=2, t=4))
        # 2C covers AC, KD and KH in the fourth pile.
        deal = (2, 3, 4, 6, 7, 8, 0, 5, 11, 1, 9, 10)
        result = classifier.analyze(deal)
        self.assertTrue(classifier.has_static_blocker(deal))
        self.assertTrue(result.certifies_loss)
        self.assertTrue(classifier.verify_certificate(deal, result.hidden_cards))
        self.assertFalse(ExactSolver().is_solvable(build_initial_state(deal, classifier.config)))

    def test_cross_pile_deadlock_adds_to_single_pile_test(self):
        classifier = DeadlockClosure(DeckConfig(n=3, k=2, t=4))
        # The black Twos block both red Kings and both black Aces across two
        # piles.  Neither black Two has every prerequisite beneath itself.
        deal = (4, 9, 2, 5, 11, 7, 10, 6, 0, 1, 3, 8)
        result = classifier.analyze(deal)
        self.assertFalse(classifier.has_static_blocker(deal))
        self.assertTrue(result.certifies_loss)
        self.assertEqual(set(result.frontier_cards), {1, 7})
        self.assertTrue(classifier.verify_certificate(deal, result.hidden_cards))
        self.assertFalse(ExactSolver().is_solvable(build_initial_state(deal, classifier.config)))

    def test_certificate_covers_every_stock_order(self):
        classifier = DeadlockClosure(DeckConfig(n=3, k=2, t=4))
        tableau = (4, 9, 2, 5, 11, 7, 10, 6, 0, 1)
        hidden = classifier.analyze(tableau + (3, 8)).hidden_cards
        for stock in permutations((3, 8)):
            self.assertTrue(classifier.verify_certificate(tableau + stock, hidden))
            self.assertTrue(classifier.certifies_loss(tableau + stock))

    def test_invalid_certificate_is_rejected(self):
        classifier = DeadlockClosure(DeckConfig(n=3, k=2, t=4))
        deal = (4, 9, 2, 5, 11, 7, 10, 6, 0, 1, 3, 8)
        self.assertFalse(classifier.verify_certificate(deal, ()))
        self.assertFalse(classifier.verify_certificate(deal, (3,)))  # Stock.
        self.assertFalse(classifier.verify_certificate(deal, (1,)))  # Initially up.
        self.assertFalse(classifier.verify_certificate(deal, (0,)))  # Supports outside set.

    def test_every_saved_n2_win_passes_relaxation(self):
        dataset = SolvabilityDataset.load(Path(__file__).with_name("results") / "k2_n2_t3.json")
        classifier = DeadlockClosure(DeckConfig(n=2, k=2))
        checked = 0
        detected = 0
        for deal, solvable in dataset.iter_deals():
            result = classifier.analyze(deal, validate=False)
            if solvable:
                self.assertFalse(result.certifies_loss)
            elif result.certifies_loss:
                self.assertTrue(classifier.verify_certificate(deal, result))
                detected += 1
            checked += 1
        self.assertEqual(checked, 5_040)
        self.assertEqual(detected, 36)

    def test_empty_space_refinement_detects_a_king_lock(self):
        config = DeckConfig(n=2, k=2)
        deal = (1, 0, 3, 2, 4, 5, 6, 7)
        basic = DeadlockClosure(config, free_stock_supports=True, free_king_spaces=True)
        refined = DeadlockClosure(config)
        self.assertFalse(basic.certifies_loss(deal))
        result = refined.analyze(deal)
        self.assertTrue(result.certifies_loss)
        self.assertFalse(result.space_possible)
        self.assertTrue(refined.verify_certificate(deal, result))
        self.assertFalse(ExactSolver().is_solvable(build_initial_state(deal, config)))

    def test_stock_support_refinement_detects_an_additional_deadlock(self):
        config = DeckConfig(n=4, k=2)
        deal = (0, 1, 8, 3, 7, 13, 12, 4, 15, 5, 10, 9, 11, 14, 6, 2)
        basic = DeadlockClosure(config, free_stock_supports=True, free_king_spaces=True)
        refined = DeadlockClosure(config, free_king_spaces=True)
        self.assertFalse(basic.certifies_loss(deal))
        result = refined.analyze(deal)
        self.assertTrue(result.certifies_loss)
        self.assertTrue(refined.verify_certificate(deal, result))
        self.assertFalse(ExactSolver().is_solvable(build_initial_state(deal, config)))

    def test_generated_small_deadlocks_agree_with_exact_solver(self):
        classifier = DeadlockClosure(DeckConfig(n=3, k=2, t=4))
        rng = random.Random(2026112002)
        deal = list(range(12))
        positives = 0
        for _ in range(10_000):
            rng.shuffle(deal)
            result = classifier.analyze(deal, validate=False)
            if result.certifies_loss:
                self.assertTrue(classifier.verify_certificate(deal, result))
                self.assertFalse(ExactSolver().is_solvable(build_initial_state(deal, classifier.config)))
                positives += 1
        self.assertGreaterEqual(positives, 10)

    def test_bad_deal_is_rejected(self):
        with self.assertRaises(ValueError):
            DeadlockClosure().certifies_loss([0] * 52)


if __name__ == "__main__":
    unittest.main()
