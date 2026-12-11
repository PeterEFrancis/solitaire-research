"""Protocol and nonmonotone-progress checks for the new return variants."""
import unittest
from types import SimpleNamespace
from unittest import mock

from brute_force import rollback_large_sample_study as large
from brute_force import variant_study as study
from solitaire.variants import config_record, variant_config


class RollbackProtocolTests(unittest.TestCase):
    def test_four_new_profiles_match_playable_rules_without_changing_base_five(self):
        self.assertEqual(len(study.PROFILES), 5)
        self.assertEqual(len(study.ROLLBACK_PROFILES), 4)
        self.assertNotIn("vegas_rollback", study.ALL_PROFILES)
        for profile in study.ROLLBACK_PROFILES:
            self.assertEqual(study.configuration(profile), config_record(variant_config(profile)))
            self.assertTrue(study.configuration(profile)["allow_foundation_to_tableau"])
        for profile in study.PROFILES:
            self.assertNotIn("allow_foundation_to_tableau", study.configuration(profile))

    def test_benchmark_enables_return_moves_only_for_new_profiles(self):
        completed = SimpleNamespace(stdout="benchmark_deals 1\nallow_foundation_to_tableau 1\nexact_fallbacks 0\nmodel_wins 0\n"
                                    "model_foundation_cards 0\nmodel_foundation_cards_squared 0\n"
                                    "model_steps 0\nmodel_cutoffs 0\n")
        for profile, enabled in (("draw3_unlimited", False), ("draw3_unlimited_rollback", True)):
            with mock.patch.object(study.subprocess, "run", return_value=completed) as run:
                study.evaluate("native", profile, study.vector({}), 1, 2026121000, 1, 1000)
            command = run.call_args.args[0]
            self.assertEqual("--allow-foundation-to-tableau" in command, enabled)

    def test_new_primary_and_replication_are_disjoint_from_all_fixed_splits(self):
        old = [(2026092601, 5000), (2026092602, 50000), (2026092699, 250000),
               (2026112093, 2500000), (2026112094, 500000),
               (2026121001, 5000), (2026121002, 50000), (2026121099, 250000)]
        checked = []
        for stream in large.STREAMS.values():
            for seed, count in old + checked:
                self.assertFalse(large.streams_overlap(stream["seed"], stream["deals"], seed, count))
            checked.append((stream["seed"], stream["deals"]))


class RollbackProgressTests(unittest.TestCase):
    def fixture(self):
        arrays = {"wins": bytes((0, 1)), "foundations": bytes((8, 52)),
                  "peak_foundations": bytes((12, 52)), "observed": bytes((18, 52)),
                  "cycles": bytes((1, 0, 2, 0))}
        counters = {"benchmark_deals": 2, "model_attempts": 2, "model_wins": 1,
                    "model_steps": 120, "model_cutoffs": 0, "model_foundation_cards": 60,
                    "model_foundation_cards_squared": 8**2 + 52**2, "exact_fallbacks": 0,
                    "benchmark_outcomes_bytes": 2, "benchmark_foundations_bytes": 2,
                    "benchmark_observed_bytes": 2, "benchmark_cycles_bytes": 4,
                    "benchmark_peak_foundations_bytes": 2,
                    "model_foundation_returns": 4, "model_rollback_attempts": 1}
        return arrays, counters

    def test_valid_return_trajectory_keeps_peak_distinct_from_terminal_count(self):
        arrays, counters = self.fixture()
        config = study.configuration("draw3_unlimited_rollback")
        self.assertEqual(large.validate_arrays(arrays, counters, 2, config), [1, 2])
        peak_curve = large.threshold_curve(arrays["peak_foundations"], arrays["wins"])
        final_curve = large.threshold_curve(arrays["foundations"], arrays["wins"])
        self.assertEqual(peak_curve[10]["deals_reaching"], 2)
        self.assertEqual(final_curve[10]["deals_reaching"], 1)

    def test_rejects_impossible_peaks_and_observation_counts(self):
        for bad in (bytes((7, 52)), bytes((52, 52)), bytes((53, 52))):
            arrays, counters = self.fixture()
            arrays["peak_foundations"] = bad
            with self.assertRaises(ValueError):
                large.validate_arrays(arrays, counters, 2, study.configuration("draw1_limited_rollback"))
        arrays, counters = self.fixture()
        arrays["observed"] = bytes((10, 52))
        with self.assertRaises(ValueError):
            large.validate_arrays(arrays, counters, 2, study.configuration("draw1_limited_rollback"))

    def test_rejects_fabricated_return_telemetry(self):
        arrays, counters = self.fixture()
        counters["model_rollback_attempts"] = 3
        with self.assertRaises(ValueError):
            large.validate_arrays(arrays, counters, 2, study.configuration("draw1_unlimited_rollback"))


if __name__ == "__main__":
    unittest.main()
