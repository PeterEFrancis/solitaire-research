"""Behavioral checks for the additive foundation-return evidence renderer."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import plot_cycles
import plot_progress
import rollback_guide
import update_strategy_guide as guide


class RollbackGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        results = ROOT / "original/brute_force/results"
        cls.records = {name: json.loads((results / f"variant-study.{name}.json").read_text())
                       for name in ("protocol", "training", "selected-policies", "confirmation")}
        cls.large = json.loads((results / "large-sample-study.json").read_text())
        cls.milestones = json.loads((results / "large-sample-milestones.json").read_text())

    def fixture(self):
        """Synthetic renamed copies exercise presentation, never create evidence."""
        records, large, milestones = map(copy.deepcopy, (self.records, self.large, self.milestones))
        for name in ("training", "selected-policies", "confirmation"):
            records[name]["variants"] = {profile: records[name]["variants"][profile.removesuffix("_rollback")]
                                         for profile in rollback_guide.ROLLBACK_PROFILES}
        records["protocol"]["options"]["profiles"] = list(rollback_guide.ROLLBACK_PROFILES)
        for split in ("primary", "replication"):
            large[split]["variants"] = {profile: large[split]["variants"][profile.removesuffix("_rollback")]
                                          for profile in rollback_guide.ROLLBACK_PROFILES}
            for row in large[split]["variants"].values():
                for policy in (row, row["scorecard"]):
                    policy["config"]["allow_foundation_to_tableau"] = True
                    policy["foundation_progress_measure"] = "maximum_during_attempt"
                    policy["foundation_return_attempts"] = 0
                    policy["foundation_return_moves"] = 0
                    policy["peak_exceeds_final_attempts"] = 0
        milestones["variants"] = {profile: milestones["variants"][profile.removesuffix("_rollback")]
                                  for profile in rollback_guide.ROLLBACK_PROFILES}
        milestones["summary"]["differences"] = []
        return records, large, milestones

    def test_public_extension_refuses_a_partial_four_rule_study(self):
        records, large, milestones = self.fixture()
        del large["replication"]["variants"]["draw3_unlimited_rollback"]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            rollback_guide.rollback_section(records, large, milestones, guide.table, guide.SIMPLE)

    def test_terminal_counts_cannot_be_presented_as_ever_reached_progress(self):
        records, large, milestones = self.fixture()
        large["primary"]["variants"]["draw1_limited_rollback"].pop("foundation_progress_measure")
        with self.assertRaisesRegex(ValueError, "recorded maxima"):
            rollback_guide.rollback_section(records, large, milestones, guide.table, guide.SIMPLE)
        with self.assertRaisesRegex(ValueError, "recorded maximum"):
            plot_progress.validate_variant(large["primary"]["variants"]["draw1_limited_rollback"])

    def test_new_results_remain_separate_from_original_data_and_vegas(self):
        records, large, milestones = self.fixture()
        before = copy.deepcopy(large)
        rendered = rollback_guide.rollback_section(records, large, milestones, guide.table, guide.SIMPLE)
        self.assertEqual(large, before)
        for label, *_ in rollback_guide.ROLLBACK_PROFILES.values():
            self.assertIn(label, rendered)
        self.assertIn("maximum number of cards simultaneously in foundations", rendered)
        self.assertIn("S, R, D, W, H", rendered)
        self.assertIn("multiple attempts", rendered)
        self.assertIn("Vegas keeps its original rules", rendered)
        self.assertIn("rollback-unlimited-cycle-progress.png", rendered)
        self.assertIn("Ending below maximum foundation count", rendered)
        self.assertNotIn("vegas.full", rendered)

    def test_plotters_accept_complete_return_variants_without_overwriting_base_pair(self):
        _records, large, _milestones = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "returns.json"
            path.write_text(json.dumps(large))
            progress, _digest = plot_progress.validated_report(path)
            cycles, _digest = plot_cycles.validated_report(path)
        self.assertEqual(set(progress["variants"]), set(rollback_guide.ROLLBACK_PROFILES))
        self.assertEqual(tuple(cycles["variants"]), plot_cycles.ROLLBACK_PROFILES)
        self.assertNotEqual(plot_cycles.ROLLBACK_PROFILES, plot_cycles.PROFILES)

    def test_observed_endpoint_does_not_round_recorded_failures_to_certainty(self):
        report = {"curves": {"observed": {"rows": [{
            "wins": 1480340, "deals_reaching": 1480397,
            "win_probability": 1480340 / 1480397,
        }]}}}
        label = plot_progress.endpoint_note(report, "observed")
        self.assertIn(">99.99%", label)
        self.assertIn("1,480,340 / 1,480,397", label)
        self.assertNotIn("100.00%", label)


if __name__ == "__main__":
    unittest.main()
