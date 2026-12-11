"""Extract empirical progress milestones from the enlarged frozen-player study."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .compare_policies import write_report
from .progress_milestones import TARGETS, first_crossing
from .variant_study import ROLLBACK_PROFILES as PROFILES
from .vegas_earnings import RESULTS

REPORT_FILE = "rollback-large-sample-milestones.json"
SOURCE_FILE = "rollback-large-sample-study.json"


def build_report(results_dir: Path = RESULTS, study=None):
    """Validate the source, or reuse a source already verified by the caller."""
    raw = (results_dir / SOURCE_FILE).read_bytes()
    saved = json.loads(raw)
    if study is None:
        from .rollback_large_sample_study import build_report as reconstruct
        study = reconstruct(results_dir=results_dir)
    if study != saved:
        raise ValueError("Enlarged study differs from its verified retained outcomes")
    primary, replication = study["primary"], study["replication"]
    variants, differences = {}, []
    agreements = fifty_percent_agreements = 0
    for profile in PROFILES:
        first, second = [split["variants"][profile] for split in (primary, replication)]
        if first["policy"] != second["policy"] or first["config"] != second["config"]:
            raise ValueError("Primary and replication rules/policies differ")
        curves = {}
        for kind in ("foundation", "observed"):
            rows = []
            for target in TARGETS:
                a = first_crossing(first["curves"][kind]["rows"], target, kind)
                b = first_crossing(second["curves"][kind]["rows"], target, kind)
                a_count = a["threshold"] if a is not None else None
                b_count = b["threshold"] if b is not None else None
                same = a_count == b_count
                agreements += int(same)
                fifty_percent_agreements += int(same and target == 50)
                if not same:
                    differences.append({"profile": profile, "kind": kind, "target_percent": target,
                                        "primary_threshold": a_count, "replication_threshold": b_count})
                rows.append({"target_percent": target, "primary": a, "replication": b})
            curves[kind] = {"milestones": rows}
        variants[profile] = {"label": first["label"], "policy": first["policy"], "config": first["config"],
                             "foundation_progress_measure": "maximum_during_attempt",
                             "sample_size": first["sample_size"], "wins": first["wins"],
                             "validation_sample_size": second["sample_size"], "validation_wins": second["wins"],
                             "curves": curves}
    return {
        "schema_version": 1,
        "foundation_progress_measure": "maximum_during_attempt",
        "source": {"file": SOURCE_FILE, "sha256": hashlib.sha256(raw).hexdigest()},
        "primary_sample_size_per_variant": primary["sample_size_per_variant"],
        "replication_sample_size_per_variant": replication["sample_size_per_variant"],
        "target_percentages": list(TARGETS),
        "method": "First integer threshold with wins * 100 >= target_percent * deals_reaching. "
                  "No rounding, interpolation, smoothing, or fitted curve. Null means not reached.",
        "interpretation": "Eventual win fraction among attempts that reached at least the stated "
                          "card count, under a fixed computer policy; not a guarantee or causal effect.",
        "uncertainty": "Pointwise Wilson intervals describe each conditional proportion, not uncertainty "
                       "in the crossing's location. Thresholds overlap within attempts. A separate "
                       "replication is reported without pooling or retuning any player.",
        "variants": variants,
        "summary": {"agreements": agreements, "total_comparisons": len(PROFILES) * 2 * len(TARGETS),
                    "fifty_percent_agreements": fifty_percent_agreements,
                    "total_fifty_percent_comparisons": len(PROFILES) * 2,
                    "agreement_definition": "Same first crossing, including both samples not reaching the target.",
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
            parser.exit(1, "Enlarged milestones differ from retained outcomes.\n")
        print("All enlarged-study milestones match retained primary and replication outcomes.")
    else:
        write_report(path, expected)
        print("Wrote", path)


if __name__ == "__main__":
    main()
