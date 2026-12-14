#!/usr/bin/env python3
"""Plot observed progress and eventual wins for frozen solitaire policies.

Reads large-sample-study.json by default; archived progress reports can be
selected with --report. Writes one two-panel PNG/SVG per variant without
simulation or fitting. Matplotlib is required only for plotting.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "original/brute_force/results/progress-study.json"
CURRENT_REPORT = DEFAULT_REPORT.with_name("large-sample-study.json")
PROFILES = ("draw1_limited", "draw1_unlimited", "draw3_limited", "draw3_unlimited", "vegas")
ROLLBACK_PROFILES = tuple(profile + "_rollback" for profile in PROFILES if profile != "vegas")
DEFAULT_LABELS = {
    "draw1_limited": "Draw one / four passes", "draw1_unlimited": "Draw one / unlimited",
    "draw3_limited": "Draw three / four passes", "draw3_unlimited": "Draw three / unlimited",
    "vegas": "Vegas / one pass",
}
DEFAULT_LABELS.update({profile: DEFAULT_LABELS[profile.removesuffix("_rollback")] + " / foundation returns"
                       for profile in ROLLBACK_PROFILES})
PAPER, INK, MUTED = "#faf9f5", "#1f3028", "#637067"
GREEN, BLUE, GRID = "#244f3e", "#426f86", "#d8ddd4"
LABELS = {
    "foundation": ("Maximum foundation cards", "Maximum foundation cards reached", GREEN),
    "observed": ("Cards revealed to a player", "Distinct cards observed", BLUE),
}


def validate_variant(report):
    sample_size, wins = report["sample_size"], report["wins"]
    if (type(sample_size) is not int or type(wins) is not int
            or not 0 < wins <= sample_size):
        raise ValueError("Require positive integer sample and win counts")
    if report["config"].get("allow_foundation_to_tableau", False):
        if report.get("foundation_progress_measure") != "maximum_during_attempt":
            raise ValueError("Foundation-return progress must use the recorded maximum, not the terminal count")
    for kind, minimum in (("foundation", 0), ("observed", 7)):
        rows = report["curves"][kind]["rows"]
        if [row["threshold"] for row in rows] != list(range(minimum, 53)):
            raise ValueError(f"Unexpected {kind} thresholds")
        previous = sample_size
        for row in rows:
            reaching = row["deals_reaching"]
            if (type(reaching) is not int or not wins <= reaching <= previous
                    or row["wins"] != wins):
                raise ValueError(f"Invalid {kind} threshold counts")
            probability = row["win_probability"]
            low, high = row["wilson_95_ci"]
            z = 1.959963984540054
            expected_p = wins / reaching
            denominator = 1 + z*z / reaching
            center = (expected_p + z*z/(2*reaching)) / denominator
            half = z * math.sqrt(expected_p*(1-expected_p)/reaching + z*z/(4*reaching*reaching)) / denominator
            if (not all(math.isfinite(value) for value in (probability, low, high))
                    or not math.isclose(probability, expected_p, abs_tol=1e-12)
                    or not math.isclose(low, max(0, center-half), abs_tol=1e-12)
                    or not math.isclose(high, min(1, center+half), abs_tol=1e-12)):
                raise ValueError(f"Invalid {kind} probability or interval")
            previous = reaching
        if rows[0]["deals_reaching"] != sample_size:
            raise ValueError("Every attempt must reach the starting threshold")
    if report["curves"]["foundation"]["rows"][-1]["deals_reaching"] != wins:
        raise ValueError("52 foundation cards must correspond to exactly the wins")


def validated_report(path, split="primary"):
    raw = path.read_bytes()
    report = json.loads(raw)
    if "primary" in report:
        if report["schema_version"] != 1 or split not in ("primary", "replication"):
            raise ValueError("Expected schema 1 and a primary or replication sample")
        report = {"schema_version": 1, **report[split], "source_split": split}
    profiles = set(report["variants"])
    if report["schema_version"] != 1 or profiles not in (set(PROFILES), set(ROLLBACK_PROFILES), set(PROFILES + ROLLBACK_PROFILES)):
        raise ValueError("Expected a complete original, foundation-return, or combined variant study")
    for name, variant in report["variants"].items():
        if name.endswith("_rollback") != bool(variant["config"].get("allow_foundation_to_tableau", False)):
            raise ValueError(f"Profile name and foundation-return rule disagree: {name}")
        validate_variant(variant)
    return report, hashlib.sha256(raw).hexdigest()


def variant_label(profile, report):
    return report.get("label", DEFAULT_LABELS[profile])


def empirical_variant_label(profile, report):
    """Use equal rule labels without changing archived frozen-fit labels."""
    base = profile.removesuffix("_rollback")
    status = "on" if report["config"].get("allow_foundation_to_tableau", False) else "off"
    return DEFAULT_LABELS[base] + f" / returns {status}"


def policy_label(profile):
    return "frozen payout policy" if profile == "vegas" else "frozen win-focused policy"


def rules_label(report):
    config = report["config"]
    draw = "draw one" if config["draw_count"] == 1 else "draw three"
    recycles = config["max_recycles"]
    passes = "unlimited passes" if recycles is None else f"{recycles + 1} stock pass" + ("es" if recycles else "")
    transfers = "partial-run transfers allowed" if config["allow_tableau_stack_splitting"] else "whole-run transfers"
    status = "on" if config.get("allow_foundation_to_tableau", False) else "off"
    returns = f" · returns {status}"
    return f"{draw} · {passes} · {transfers}" + returns


def plot_style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "text.parse_math": False,
        "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED,
        "ytick.color": MUTED, "svg.hashsalt": "solitaire-progress-study",
    })


def draw_curve(ax, rows, kind):
    from matplotlib.ticker import PercentFormatter

    title, xlabel, color = LABELS[kind]
    x = [row["threshold"] for row in rows]
    y = [row["win_probability"] for row in rows]
    low = [row["wilson_95_ci"][0] for row in rows]
    high = [row["wilson_95_ci"][1] for row in rows]
    ax.set_facecolor(PAPER)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, linewidth=.7)
    ax.fill_between(x, low, high, color=color, alpha=.20, linewidth=0)
    ax.plot(x, y, color=color, linewidth=2.3, marker="o", markersize=2.5)
    ax.set_xlim(x[0], 53)
    ax.set_ylim(0, 1.035)
    ax.set_yticks([0, .2, .4, .6, .8, 1])
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xticks([0, 10, 20, 30, 40, 52] if kind == "foundation" else [7, 15, 25, 35, 45, 52])
    ax.set_xlabel(xlabel, labelpad=12)
    ax.set_ylabel("Chance of eventually winning", labelpad=10)
    ax.set_title(title, loc="left", pad=16, fontsize=14, color=INK, weight="bold")
    ax.tick_params(axis="both", length=0, pad=7)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def endpoint_note(report, kind):
    row = report["curves"][kind]["rows"][-1]
    if kind == "foundation":
        return f"52 cards = already won · {row['deals_reaching']:,} attempts"
    if row["win_probability"] < 1 and round(100 * row["win_probability"], 2) == 100:
        return (f"All 52 seen: >99.99% won · {row['wins']:,} / "
                f"{row['deals_reaching']:,} attempts")
    return (f"All 52 seen: {row['win_probability']:.2%} went on to win"
            f" · {row['deals_reaching']:,} attempts")


def save_figure(fig, stem, description):
    import matplotlib.pyplot as plt
    fig.savefig(stem.with_suffix(".png"), dpi=190, metadata={"Description": description})
    fig.savefig(stem.with_suffix(".svg"), metadata={"Date": None, "Description": description})
    svg = stem.with_suffix(".svg")
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)
    print(f"Wrote {stem.with_suffix('.png')} and .svg")


def plot(report_path, output_directory, split="primary"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    study, digest = validated_report(report_path, split)
    output_directory.mkdir(parents=True, exist_ok=True)
    plot_style()
    for profile in (name for name in PROFILES + ROLLBACK_PROFILES if name in study["variants"]):
        report = study["variants"][profile]
        fig = plt.figure(figsize=(13.2, 7.6), facecolor=PAPER)
        fig.text(.075, .945, f"{empirical_variant_label(profile, report)}: progress and winning", fontsize=21, weight="bold")
        fig.text(.075, .902, "Chance of eventual victory among attempts reaching at least the count shown", color=MUTED, fontsize=11)
        fig.text(.075, .864, (
            f"{report['sample_size']:,} held-out attempts · {policy_label(profile)} · "
            f"starting win rate {report['wins'] / report['sample_size']:.2%}"
        ), color=MUTED, fontsize=10)
        for left, kind in ((.075, "foundation"), (.57, "observed")):
            ax = fig.add_axes((left, .30, .385, .48))
            draw_curve(ax, report["curves"][kind]["rows"], kind)
            if kind == "observed":
                ax.set_ylabel("")
            fig.text(left, .188, endpoint_note(report, kind), color=LABELS[kind][2], fontsize=9.5, weight="bold")
        fig.text(.075, .140, "Observed = cards individually seen in the tableau or as the waste top; includes foundations and remembered cards.", color=MUTED, fontsize=9.5)
        fig.text(.075, .105, "Each attempt counts once per threshold. Shading: pointwise 95% Wilson intervals. Model peeking is excluded from the count.", color=MUTED, fontsize=9.5)
        fig.text(.075, .070, "All wins cross every threshold, so rising curves alone do not show a causal effect. All policies have full information.", color=MUTED, fontsize=9.5)
        fig.text(.075, .035, rules_label(report) + " · 1,000-move budget · one attempt per deal", color=MUTED, fontsize=9.5)
        sample = study.get("source_split", "original")
        description = f"Progress-conditioned eventual wins for {profile}; {sample} sample. Source JSON SHA-256: {digest}"
        save_figure(fig, output_directory / f"{profile}-progress", description)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=CURRENT_REPORT)
    parser.add_argument("--output-directory", type=Path, default=DEFAULT_REPORT.parent)
    parser.add_argument("--split", choices=("primary", "replication"), default="primary",
                        help="Sample to plot when using a large-sample-study report")
    parser.add_argument("--check", action="store_true", help="Validate source counts without plotting")
    args = parser.parse_args()
    if args.check:
        _, digest = validated_report(args.report, args.split)
        print("Progress counts and probabilities verified; source SHA-256:", digest)
    else:
        plot(args.report, args.output_directory, args.split)


if __name__ == "__main__":
    main()
