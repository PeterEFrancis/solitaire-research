import unittest
import json

from brute_force.published_klondike import (
    BG_COUNTS, CP2025_COUNTS, MT19937, OutcomeCounts, boost_uniform,
    conservative_interval, deal_shuffled_cards, load_status_sets,
    reclassified_counts, solvitaire_deal, unknown_seeds, HERE,
)


class PublishedKlondikeTests(unittest.TestCase):
    def test_mt19937_matches_standard_engine_reference(self):
        engine = MT19937(5489)
        self.assertEqual([engine.next_u32() for _ in range(10)], [
            3499211612, 581869302, 3890346734, 3586334585, 545404204,
            4161255391, 3922919429, 949333985, 2715962298, 1323567403,
        ])

    def test_boost_uniform_rejects_incomplete_top_bucket(self):
        class Engine:
            def __init__(self):
                self.values = iter((0xffffffff, 0))

            def next_u32(self):
                return next(self.values)

        self.assertEqual(boost_uniform(Engine(), 52), 0)

    def test_diagonal_deal_and_stock_draw_direction(self):
        self.assertEqual(deal_shuffled_cards(tuple(range(52))), (
            21,
            22, 15,
            23, 16, 10,
            24, 17, 11, 6,
            25, 18, 12, 7, 3,
            26, 19, 13, 8, 4, 1,
            27, 20, 14, 9, 5, 2, 0,
        ) + tuple(range(28, 52)))

    def test_seed_deals_conserve_cards_and_reject_invalid_seed(self):
        for seed in (0, 1, 7285, 1000000, 0xffffffff):
            self.assertEqual(set(solvitaire_deal(seed)), set(range(52)))
        with self.assertRaises(ValueError):
            solvitaire_deal(-1)
        with self.assertRaises(ValueError):
            solvitaire_deal(True)

    def test_official_cc0_statuses_partition_the_published_sample(self):
        statuses = load_status_sets()
        self.assertEqual({status: len(seeds) for status, seeds in statuses.items()},
                         {"solved": 819371, "unsolvable": 180472, "unknown": 157})
        self.assertEqual(unknown_seeds(), tuple(sorted(statuses["unknown"])))

    def test_only_published_unknowns_can_be_reclassified(self):
        self.assertEqual(reclassified_counts({7285: "win", 27587: "loss"}), OutcomeCounts(819372, 180473, 155))
        with self.assertRaises(ValueError):
            reclassified_counts({1: "win"})
        with self.assertRaises(ValueError):
            reclassified_counts({7285: "timeout"})

    def test_conservative_wilson_reproduces_both_published_comparisons(self):
        bg = conservative_interval(BG_COUNTS)
        cp = conservative_interval(CP2025_COUNTS)
        self.assertAlmostEqual(bg["lower"], .8186157548912068, places=14)
        self.assertAlmostEqual(bg["upper"], .8202805352578063, places=14)
        self.assertAlmostEqual(cp["lower"], .8186267727472509, places=14)
        self.assertAlmostEqual(cp["upper"], .8202176380733479, places=14)
        self.assertGreater(cp["lower"], bg["lower"])
        self.assertLess(cp["upper"], bg["upper"])

    def test_all_full_position_exports_match_the_official_solver_audit(self):
        audit = json.loads((HERE / "results/published-solvitaire-seed-audit.json").read_text())
        self.assertEqual(audit["distinct_seeds_checked"], 165)
        self.assertEqual(audit["canonical_positions_compared"], 8580)
        self.assertEqual(audit["full_hidden_card_and_stock_import_roundtrips"], 165)
        self.assertEqual(len(audit["unmodified_cli_import_checks"]), 11)
        self.assertTrue(all(row["matched"] for row in audit["unmodified_cli_import_checks"]))
        for record in audit["records"]:
            self.assertEqual(solvitaire_deal(record["seed"]), tuple(record["canonical_deal"]))
        self.assertTrue(set(unknown_seeds()) <= {record["seed"] for record in audit["records"]})


if __name__ == "__main__":
    unittest.main()
