import unittest

from .progress_study import threshold_curve, validate_observed


class ProgressStudyTests(unittest.TestCase):
    def test_each_attempt_counted_once_and_exact_threshold_failure_included(self):
        rows = threshold_curve(bytes([0, 7, 52, 10, 52]), bytes([0, 0, 1, 0, 1]))
        self.assertEqual((rows[0]["deals_reaching"], rows[0]["win_probability"]), (5, 2 / 5))
        self.assertEqual((rows[7]["deals_reaching"], rows[7]["win_probability"]), (4, 1 / 2))
        self.assertEqual((rows[10]["deals_reaching"], rows[10]["win_probability"]), (3, 2 / 3))
        self.assertEqual((rows[11]["deals_reaching"], rows[11]["win_probability"]), (2, 1))
        self.assertEqual(rows[52]["wins"], 2)

    def test_all_cards_observed_does_not_imply_win(self):
        observed, wins, foundations = bytes([7, 20, 52, 52, 52]), bytes([0, 0, 1, 0, 1]), bytes([0, 7, 52, 10, 52])
        validate_observed(observed, wins, foundations)
        rows = threshold_curve(observed, wins, minimum=7)
        self.assertEqual(rows[0]["threshold"], 7)
        self.assertEqual(rows[-1]["deals_reaching"], 3)
        self.assertEqual(rows[-1]["win_probability"], 2 / 3)

    def test_bad_observation_counts_rejected(self):
        for observed, wins, foundations in (([6], [0], [0]), ([51], [1], [52]), ([20], [0], [21]), ([53], [0], [0])):
            with self.subTest(observed=observed, wins=wins, foundations=foundations):
                with self.assertRaises(ValueError):
                    validate_observed(bytes(observed), bytes(wins), bytes(foundations))

    def test_unreached_threshold_is_missing_not_zero(self):
        row = threshold_curve(bytes([3, 4]), bytes([0, 0]))[5]
        self.assertEqual(row["deals_reaching"], 0)
        self.assertIsNone(row["win_probability"])
        self.assertIsNone(row["wilson_95_ci"])


if __name__ == "__main__":
    unittest.main()
