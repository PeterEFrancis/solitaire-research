"""Report empirical progress milestones without curve fits or interpolation.

From original/, run ``python3 -m brute_force.progress_milestones`` to generate
the report, or add ``--check`` to verify it from retained per-deal evidence.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path

from .compare_policies import write_report
from . import progress_study, progress_validation
from .progress_study import digest
from .variant_study import PROFILES
from .vegas_earnings import RESULTS


REPORT_FILE = "progress-milestones.json"
TARGETS = (50, 75, 90, 95, 99)


def first_crossing(rows, target_percent, kind):
    """Find the first observed integer crossing using exact integer arithmetic."""
    previous = None
    for row in rows:
        if row["deals_reaching"] and row["wins"] * 100 >= target_percent * row["deals_reaching"]:
            return {**row, "previous": previous,
                    "already_at_deal": row["threshold"] == rows[0]["threshold"],
                    "already_won": kind == "foundation" and row["threshold"] == 52}
        previous = row
    return None


def build_report(results_dir: Path = RESULTS):
    original_path = results_dir / progress_study.REPORT_FILE
    original_raw = original_path.read_bytes()
    original = json.loads(original_raw)
    if original != progress_study.build_report(results_dir):
        raise ValueError("original progress report differs from retained outcomes")
    validation_path = results_dir / progress_validation.REPORT_FILE
    validation_raw = validation_path.read_bytes()
    with redirect_stdout(io.StringIO()):
        validation = progress_validation.check(results_dir)
    original_sizes = {sample["sample_size"] for sample in original["variants"].values()}
    original_seeds = {sample["test_seed"] for sample in original["variants"].values()}
    if original_sizes != {250000} or len(original_seeds) != 1:
        raise ValueError("expected the original paired 250000-deal study in every profile")
    variants, differences = {}, []
    agreements = fifty_percent_agreements = 0
    for profile in PROFILES:
        primary, replication = original["variants"][profile], validation["variants"][profile]
        if (primary["policy"] != replication["policy"] or primary["config"] != replication["config"]
                or primary["max_steps"] != replication["max_steps"]):
            raise ValueError(f"primary and replication policies or rules differ: {profile}")
        curves = {}
        for kind in ("foundation", "observed"):
            primary_rows, replication_rows = [sample["curves"][kind]["rows"]
                                              for sample in (primary, replication)]
            milestones = []
            for target in TARGETS:
                crossing = first_crossing(primary_rows, target, kind)
                repeated = first_crossing(replication_rows, target, kind)
                primary_threshold = crossing["threshold"] if crossing else None
                replication_threshold = repeated["threshold"] if repeated else None
                same = primary_threshold == replication_threshold
                agreements += int(same)
                fifty_percent_agreements += int(same and target == 50)
                if not same:
                    differences.append({"profile": profile, "kind": kind, "target_percent": target,
                                        "primary_threshold": primary_threshold,
                                        "replication_threshold": replication_threshold})
                milestones.append({"target_percent": target, "primary": crossing, "replication": repeated})
            curves[kind] = {"milestones": milestones,
                            "primary_initial": primary_rows[0], "primary_last": primary_rows[-1],
                            "replication_initial": replication_rows[0], "replication_last": replication_rows[-1]}
        variants[profile] = {"variant": profile, "label": primary["label"],
                             "policy": primary["policy"], "config": primary["config"],
                             "sample_size": primary["sample_size"], "wins": primary["wins"],
                             "validation_sample_size": replication["sample_size"],
                             "validation_wins": replication["wins"], "curves": curves}
    return {
        "schema_version": 1, "target_percentages": list(TARGETS),
        "method": "First integer threshold whose empirical conditional win rate reaches the target; "
                  "compare wins * 100 >= target_percent * deals_reaching, without rounding, "
                  "interpolation, fitting, or smoothing. Null means the target was not reached.",
        "estimand": "P(eventual win under this fixed playing policy | attempt ever reaches at least threshold)",
        "interpretation": "All winning attempts reach every threshold, making these selected-attempt "
                          "curves nondecreasing by construction. Milestones are descriptive conditional "
                          "rates, not a causal effect or a guarantee for a particular position.",
        "flags": {"already_at_deal": "The target is already reached at foundation 0 or observed 7, "
                                     "so it does not identify a later progress milestone.",
                  "already_won": "Foundation threshold 52 means the game has already been won; "
                                 "observing all 52 identities does not mean the game is won."},
        "uncertainty": "Intervals are pointwise 95% Wilson intervals for the conditional proportion "
                       "at the reported threshold, not confidence intervals for the threshold itself. "
                       "Thresholds overlap within deals. Replication uses a separate 50000-deal sample "
                       "with the same frozen playing policy; no parameters were refitted.",
        "sources": {
            "primary": {"file": progress_study.REPORT_FILE, "sha256": digest(original_raw),
                        "sample_size_per_variant": 250000, "test_seed": next(iter(original_seeds))},
            "replication": {"file": progress_validation.REPORT_FILE, "sha256": digest(validation_raw),
                            "sample_size_per_variant": validation["sample_size_per_variant"],
                            "test_seed": validation["test_seed"],
                            "protocol_sha256": validation["protocol_sha256"]},
        },
        "variants": variants,
        "summary": {"fifty_percent_agreements": fifty_percent_agreements,
                    "total_fifty_percent_comparisons": len(PROFILES) * 2,
                    "agreements": agreements, "total_comparisons": len(PROFILES) * 2 * len(TARGETS),
                    "agreement_definition": "The same first integer threshold in both samples, "
                                            "including both samples never reaching the target.",
                    "differences": differences},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    expected = build_report(args.results_dir)
    path = args.results_dir / REPORT_FILE
    if args.check:
        if json.loads(path.read_bytes()) != expected:
            parser.exit(1, "Empirical milestone report differs from retained evidence.\n")
        print("Verified all 50 empirical milestone comparisons from retained original and fresh outcomes.")
    else:
        write_report(path, expected)
        print("Wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
