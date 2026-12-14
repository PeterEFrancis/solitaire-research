"""Check unified presentation against independent arithmetic on saved reports."""

import copy
import json
from pathlib import Path
import re
import unittest

import nine_game_progress as progress


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "original/brute_force/results"
ORDER = (
    "draw1_limited", "draw1_limited_rollback",
    "draw1_unlimited", "draw1_unlimited_rollback",
    "draw3_limited", "draw3_limited_rollback",
    "draw3_unlimited", "draw3_unlimited_rollback", "vegas",
)
LABELS = (
    "Draw one / four passes / returns off", "Draw one / four passes / returns on",
    "Draw one / unlimited / returns off", "Draw one / unlimited / returns on",
    "Draw three / four passes / returns off", "Draw three / four passes / returns on",
    "Draw three / unlimited / returns off", "Draw three / unlimited / returns on",
    "Vegas / one pass / returns off",
)


def table(headings, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |"
                     for row in (headings, ("---",) * len(headings), *rows))


def first_threshold(rows, target):
    # Use integer division as an independent check of the displayed target,
    # including equality at an exact target before percentages are rounded.
    return next((row for row in rows
                 if (row["wins"] * 100) // row["deals_reaching"] >= target), None)


def rate(wins, attempts):
    if not attempts:
        return "—"
    value = wins / attempts
    return ">99.99%" if value < 1 and round(value * 100, 2) == 100 else f"{value:.2%}"


def threshold_text(row, kind):
    if row is None:
        return "Not reached"
    initial = 0 if kind == "foundation" else 7
    return f"Already ({initial})" if row["threshold"] == initial else str(row["threshold"])


class NineGameProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = [
            json.loads((RESULTS / name).read_text())
            for name in (
                "large-sample-study.json", "rollback-large-sample-study.json",
                "large-sample-milestones.json", "rollback-large-sample-milestones.json",
            )
        ]
        cls.rendered = progress.progress_section(*cls.inputs, table)

    def source(self, profile):
        return self.inputs[1 if profile.endswith("_rollback") else 0]

    def game_section(self, profile):
        marker = "{#progress-" + profile.replace("_", "-") + "}"
        after = self.rendered[self.rendered.index(marker) + len(marker):]
        return after.split("\n### ", 1)[0]

    def test_all_nine_have_equal_format_and_matched_order_without_input_mutation(self):
        before = copy.deepcopy(self.inputs)
        self.assertEqual(progress.progress_section(*self.inputs, table), self.rendered)
        self.assertEqual(self.inputs, before)
        positions = []
        for profile, label in zip(ORDER, LABELS):
            heading = "### " + label + " {#progress-" + profile.replace("_", "-") + "}"
            self.assertEqual(self.rendered.count(heading), 1)
            positions.append(self.rendered.index(heading))
            for extension in ("png", "svg"):
                path = f"brute_force/results/{profile}-progress.{extension}"
                self.assertEqual(self.rendered.count(path), 1)
                self.assertTrue((ROOT / "original" / path).is_file())
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(self.rendered.count(
            "| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |"), 9)
        self.assertEqual(self.rendered.count("primary attempts** that observed all 52 identities"), 9)
        self.assertIn("different deal cohorts", self.rendered)
        self.assertIn("an off/on pair is not a paired comparison on common deals", self.rendered)
        for seed in (2026112093, 2026112094, 2026121093, 2026121094):
            self.assertIn(str(seed), self.rendered)

    def test_every_displayed_milestone_is_first_integer_crossing_of_actual_counts(self):
        for profile in ORDER:
            variant = self.source(profile)["primary"]["variants"][profile]
            section = self.game_section(profile)
            for target in (50, 75, 90, 95, 99):
                fields = [f"{target}%"]
                for kind in ("foundation", "observed"):
                    row = first_threshold(variant["curves"][kind]["rows"], target)
                    fields.extend((threshold_text(row, kind),
                                   rate(row["wins"], row["deals_reaching"]) if row else "—"))
                self.assertIn("| " + " | ".join(fields) + " |", section,
                              f"{profile}/{target}")

    def test_combined_replication_numbers_count_comparisons_without_pooling_deals(self):
        agreements = fifty = total = fifty_total = 0
        for profile in ORDER:
            study = self.source(profile)
            for kind in ("foundation", "observed"):
                for target in (50, 75, 90, 95, 99):
                    points = [first_threshold(study[split]["variants"][profile]["curves"][kind]["rows"],
                                              target) for split in ("primary", "replication")]
                    thresholds = [point["threshold"] if point else None for point in points]
                    same = thresholds[0] == thresholds[1]
                    agreements += same
                    total += 1
                    fifty += same and target == 50
                    fifty_total += target == 50
        self.assertEqual((agreements, total, fifty, fifty_total), (86, 90, 17, 18))
        self.assertIn(f"**{agreements} of {total}**", self.rendered)
        self.assertIn(f"**{fifty} of {fifty_total}**", self.rendered)
        self.assertIn("| Returns off | 9 / 10 | 47 / 50 |", self.rendered)
        self.assertIn("| Returns on | 8 / 8 | 39 / 40 |", self.rendered)
        self.assertIn("counts of comparisons", self.rendered)
        self.assertIn("not pooled winning attempts or a combined win probability", self.rendered)

    def test_four_unlimited_games_use_identical_primary_and_replication_pass_tables(self):
        for profile in (name for name in ORDER if "_unlimited" in name):
            marker = "{#stock-cycles-" + profile.replace("_", "-") + "}"
            section = self.rendered.split(marker, 1)[1].split("\n#### ", 1)[0]
            self.assertIn("| Pass begun | Primary attempts | Primary win rate | "
                          "Replication attempts | Replication win rate |", section)
            source = self.source(profile)
            variants = [source[split]["variants"][profile] for split in ("primary", "replication")]
            maxima = [variant["cycles"]["max_cycles"] for variant in variants]
            thresholds = sorted({k for k in (1, 2, 3, 4, 5, 10, 20, *maxima) if k <= max(maxima)})
            for threshold in thresholds:
                fields = [str(threshold)]
                for variant in variants:
                    # Sum disjoint histogram bins directly rather than using
                    # the renderer's tail accumulation or saved curve rates.
                    bins = [item for item in variant["cycles"]["histogram"]
                            if item["cycles"] >= threshold]
                    attempts = sum(item["deals"] for item in bins)
                    wins = sum(item["wins"] for item in bins)
                    fields.extend((f"{attempts:,}", rate(wins, attempts)))
                self.assertIn("| " + " | ".join(fields) + " |", section)
        for stem in ("unlimited-cycle-progress", "rollback-unlimited-cycle-progress"):
            self.assertEqual(self.rendered.count(f"brute_force/results/{stem}.png"), 1)
            self.assertEqual(self.rendered.count(f"brute_force/results/{stem}.svg"), 1)
        # The returns-off draw-one replication reached pass 85; the primary
        # cohort stopped at 84. The missing primary group is zero, not a rate.
        self.assertIn("| 85 | 0 | — |", self.rendered)

    def test_rounding_does_not_turn_observed_failures_into_certainty(self):
        checked = 0
        for profile in ORDER:
            point = self.source(profile)["primary"]["variants"][profile]["curves"]["observed"]["rows"][-1]
            if point["wins"] < point["deals_reaching"] and round(
                    100 * point["wins"] / point["deals_reaching"], 2) == 100:
                section = self.game_section(profile)
                self.assertIn(f"**{point['wins']:,} eventually won (>99.99%)**", section)
                self.assertNotIn("eventually won (100.00%)", section)
                checked += 1
        self.assertGreater(checked, 0)

    def test_anchor_aliases_are_retained_and_no_id_is_duplicated(self):
        explicit = re.findall(r"\{#([\w-]+)\}", self.rendered)
        aliases = re.findall(r'<a id="([\w-]+)">', self.rendered)
        self.assertEqual(len(explicit + aliases), len(set(explicit + aliases)))
        for old_anchor in ("progress-and-winning", "progress-milestones", "progress-milestone-check",
                           "stock-cycles", "foundation-return-progress", "foundation-return-milestone-check",
                           "foundation-return-cycles", "progress-vegas"):
            self.assertIn(old_anchor, explicit + aliases)

    def test_renderer_rejects_mislabeled_measure_or_inconsistent_saved_arithmetic(self):
        cases = (
            ("missing_game", "Incomplete"),
            ("terminal_foundations", "foundation maxima"),
            ("wrong_crossing", "integer crossing"),
            ("wrong_summary", "agreement summary"),
            ("wrong_cycle_group", "histogram"),
            ("wrong_probability", "probability"),
        )
        for defect, error in cases:
            with self.subTest(defect=defect):
                inputs = copy.deepcopy(self.inputs)
                if defect == "missing_game":
                    del inputs[1]["replication"]["variants"]["draw1_limited_rollback"]
                elif defect == "terminal_foundations":
                    inputs[1]["primary"]["variants"]["draw1_limited_rollback"][
                        "foundation_progress_measure"] = "terminal"
                elif defect == "wrong_crossing":
                    inputs[2]["variants"]["draw3_unlimited"]["curves"]["foundation"][
                        "milestones"][0]["primary"]["threshold"] += 1
                elif defect == "wrong_summary":
                    inputs[3]["summary"]["agreements"] += 1
                elif defect == "wrong_cycle_group":
                    inputs[1]["primary"]["variants"]["draw1_unlimited_rollback"][
                        "cycles"]["rows"][-1]["deals_reaching"] += 1
                elif defect == "wrong_probability":
                    inputs[0]["primary"]["variants"]["vegas"]["curves"]["observed"][
                        "rows"][0]["win_probability"] += .001
                with self.assertRaisesRegex(ValueError, error):
                    progress.progress_section(*inputs, table)


if __name__ == "__main__":
    unittest.main()
