#!/usr/bin/env python3
"""Plot empirical eventual-win rates by stock passes begun, without fitting.

Reads large-sample-study.json by default; archived cycle-study.json can be
selected with --report. --check validates counts, conditional probabilities and
Wilson intervals using only the standard library. Plotting needs Matplotlib.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

from plot_progress import BLUE, GREEN, GRID, INK, MUTED, PAPER, plot_style, save_figure


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "original/brute_force/results/cycle-study.json"
CURRENT_REPORT = DEFAULT_REPORT.with_name("large-sample-study.json")
PROFILES = ("draw1_unlimited", "draw3_unlimited")
ROLLBACK_PROFILES = tuple(profile + "_rollback" for profile in PROFILES)


def report_profiles(variants):
    """Keep original and foundation-return figures in separate two-panel pairs."""
    if set(ROLLBACK_PROFILES) <= set(variants) and not set(PROFILES) & set(variants):
        return ROLLBACK_PROFILES
    if set(PROFILES) <= set(variants) and not set(ROLLBACK_PROFILES) & set(variants):
        return PROFILES
    raise ValueError("Require one complete pair of unlimited rule variants")


def wilson(wins, attempts):
    z = 1.959963984540054
    p = wins / attempts
    denominator = 1 + z*z / attempts
    center = (p + z*z / (2*attempts)) / denominator
    half = z * math.sqrt(p*(1-p)/attempts + z*z/(4*attempts*attempts)) / denominator
    return max(0.0, center-half), min(1.0, center+half)


def validate_variant(profile, variant):
    sample, wins, maximum = (variant[key] for key in ("sample_size", "wins", "max_cycles"))
    if (any(type(value) is not int for value in (sample, wins, maximum))
            or not sample > 0 or not 0 <= wins <= sample or maximum < 1):
        raise ValueError(f"Invalid sample or cycle count for {profile}")
    config = variant["config"]
    if (config["max_recycles"] is not None
            or config["draw_count"] != (1 if profile.startswith("draw1_") else 3)
            or profile.endswith("_rollback") != bool(config.get("allow_foundation_to_tableau", False))):
        raise ValueError(f"Expected unlimited recycling with the matching draw count: {profile}")
    if not variant["policy"] or not variant["label"]:
        raise ValueError(f"Missing policy or label for {profile}")
    rows = variant["rows"]
    if (any(type(row["threshold"]) is not int for row in rows)
            or [row["threshold"] for row in rows] != list(range(1, maximum+1))):
        raise ValueError(f"Cycle thresholds must cover 1 through max_cycles: {profile}")
    previous_reaching, previous_wins = sample, wins
    for row in rows:
        reaching, won = row["deals_reaching"], row["wins"]
        if (type(reaching) is not int or type(won) is not int
                or not 1 <= reaching <= previous_reaching
                or not 0 <= won <= min(reaching, previous_wins)
                or reaching-won > previous_reaching-previous_wins):
            raise ValueError(f"Cycle cohorts must be nested: {profile}/{row['threshold']}")
        probability = row["win_probability"]
        low, high = row["wilson_95_ci"]
        expected_low, expected_high = wilson(won, reaching)
        if (not all(math.isfinite(value) for value in (probability, low, high))
                or not math.isclose(probability, won/reaching, abs_tol=1e-12)
                or not math.isclose(low, expected_low, abs_tol=1e-12)
                or not math.isclose(high, expected_high, abs_tol=1e-12)):
            raise ValueError(f"Wrong probability or Wilson interval: {profile}/{row['threshold']}")
        previous_reaching, previous_wins = reaching, won
    if rows[0]["deals_reaching"] != sample or rows[0]["wins"] != wins:
        raise ValueError(f"Every attempt must begin the first stock pass: {profile}")


def validated_report(path, split="primary"):
    raw = path.read_bytes()
    report = json.loads(raw)
    if "primary" in report:
        if report["schema_version"] != 1 or split not in ("primary", "replication"):
            raise ValueError("Expected schema 1 and a primary or replication sample")
        profiles = report_profiles(report[split]["variants"])
        report = {"schema_version": 1, "source_split": split, "variants": {
            profile: {**report[split]["variants"][profile], **report[split]["variants"][profile]["cycles"]}
            for profile in profiles
        }}
    profiles = report_profiles(report["variants"])
    if report["schema_version"] != 1 or set(report["variants"]) != set(profiles):
        raise ValueError("Expected exactly the two unlimited-recycle variants")
    for profile, variant in report["variants"].items():
        validate_variant(profile, variant)
    return report, hashlib.sha256(raw).hexdigest()


def style_axes(ax):
    ax.set_facecolor(PAPER)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, linewidth=.7)
    ax.tick_params(axis="both", length=0, pad=7)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def cycle_axis(ax, maximum):
    from matplotlib.ticker import FixedLocator, MaxNLocator, NullLocator, ScalarFormatter

    if maximum <= 80:
        ax.set_xlim(.6, maximum+.4 if maximum > 1 else 1.4)
        if maximum <= 15:
            ax.set_xticks(range(1, maximum+1))
        else:
            locator = MaxNLocator(nbins=9, integer=True, min_n_ticks=3)
            gap = .06 * (maximum-1)
            ticks = [int(value) for value in locator.tick_values(1, maximum)
                     if 1+gap <= value <= maximum-gap]
            ax.set_xticks([1, *ticks, maximum])
        return "Stock pass begun (first pass = 1)"
    # Retain every observed pass. Log spacing makes early passes visible when
    # an exceptionally long tail would otherwise squeeze them together.
    ticks = {1, maximum}
    for power in range(int(math.log10(maximum))+1):
        ticks.update(k*10**power for k in (1, 2, 5) if k*10**power <= maximum)
    ticks = {tick for tick in ticks if tick == maximum or maximum/tick >= 1.5}
    ax.set_xscale("log")
    ax.set_xlim(.9, maximum*1.08)
    ax.xaxis.set_major_locator(FixedLocator(sorted(ticks)))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(ScalarFormatter())
    return "Stock pass begun (log scale; first pass = 1)"


def plot(report_path, output_directory, split="primary"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator, PercentFormatter

    study, digest = validated_report(report_path, split)
    profiles = report_profiles(study["variants"])
    rollback = profiles == ROLLBACK_PROFILES
    output_directory.mkdir(parents=True, exist_ok=True)
    plot_style()
    plt.rcParams["svg.hashsalt"] = "solitaire-unlimited-cycle-progress"
    fig = plt.figure(figsize=(13.2, 9.4), facecolor=PAPER)
    title = ("Unlimited recycling with foundation returns: later passes and winning" if rollback
             else "Unlimited recycling: later stock passes and winning")
    fig.text(.075, .951, title, fontsize=21 if not rollback else 18, weight="bold")
    fig.text(.075, .909, "Eventual wins among attempts that began at least the stock pass shown", color=MUTED, fontsize=11)
    fig.text(.075, .876, "The initial pass is 1; each actual recycle begins the next pass.", color=MUTED, fontsize=10)
    for column, profile, color in ((0, profiles[0], GREEN), (1, profiles[1], BLUE)):
        variant = study["variants"][profile]
        rows, maximum = variant["rows"], variant["max_cycles"]
        left = .09 if column == 0 else .585
        rate_ax = fig.add_axes((left, .49, .37, .30))
        count_ax = fig.add_axes((left, .28, .37, .13), sharex=rate_ax)
        x = [row["threshold"] for row in rows]
        p = [row["win_probability"] for row in rows]
        reaching = [row["deals_reaching"] for row in rows]
        errors = [[max(0, row["win_probability"]-row["wilson_95_ci"][0]) for row in rows],
                  [max(0, row["wilson_95_ci"][1]-row["win_probability"]) for row in rows]]
        for ax in (rate_ax, count_ax):
            style_axes(ax)
        rate_ax.errorbar(x, p, yerr=errors, fmt="o", color=color, markersize=4,
                         capsize=2, elinewidth=1, capthick=.9, linestyle="none")
        rate_ax.set_ylim(-.025, 1.04)
        rate_ax.set_yticks([0, .25, .5, .75, 1])
        rate_ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        rate_ax.set_title(variant["label"], loc="left", pad=25, fontsize=14, weight="bold")
        rate_ax.text(0, 1.045, f"{variant['sample_size']:,} attempts · initial win rate {variant['wins']/variant['sample_size']:.2%}",
                     transform=rate_ax.transAxes, color=MUTED, fontsize=9.5)
        rate_ax.tick_params(labelbottom=False)
        if column == 0:
            rate_ax.set_ylabel("Eventual win percentage", labelpad=10)
        count_ax.step(x, reaching, where="post", color=color, linewidth=1.6)
        count_ax.scatter(x, reaching, s=11, color=color, zorder=3)
        count_ax.set_yscale("log")
        count_ax.set_ylim(.8, max(reaching)*2)
        count_ax.yaxis.set_major_locator(LogLocator(base=10, numticks=5))
        count_ax.yaxis.set_minor_locator(NullLocator())
        count_ax.yaxis.set_major_formatter(FuncFormatter(lambda value, position: f"{value:,.0f}"))
        count_ax.set_title("Attempts reaching each pass (log scale)", loc="left", pad=14, fontsize=10)
        xlabel = cycle_axis(count_ax, maximum)
        count_ax.set_xlabel(xlabel, labelpad=10, fontsize=10)
        last = rows[-1]
        wins_label = "win" if last["wins"] == 1 else "wins"
        attempts_label = "attempt" if last["deals_reaching"] == 1 else "attempts"
        fig.text(left, .205, f"Last observed pass: {maximum} · {last['wins']:,} {wins_label} / {last['deals_reaching']:,} {attempts_label}", color=color, fontsize=10, weight="bold")
    fig.text(.075, .146, "Dots are empirical proportions; bars are pointwise 95% Wilson intervals. Every observed pass is shown.", color=MUTED, fontsize=10)
    fig.text(.075, .109, "Early wins and early losses leave later groups, so win percentages can rise or fall. Small late groups are uncertain.", color=MUTED, fontsize=10)
    fig.text(.075, .072, "Each attempt counts once per pass threshold. Recycling itself is not shown to cause better or worse outcomes.", color=MUTED, fontsize=10)
    fig.text(.075, .035, "Frozen full-information players · unlimited recycles · 1,000-move budget · one attempt per deal", color=MUTED, fontsize=10)
    sample = study.get("source_split", "original")
    description = f"Empirical eventual-win rates by unlimited stock passes begun; {sample} sample. Source JSON SHA-256: " + digest
    save_figure(fig, output_directory / ("rollback-unlimited-cycle-progress" if rollback else "unlimited-cycle-progress"), description)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=CURRENT_REPORT)
    parser.add_argument("--output-directory", type=Path, default=DEFAULT_REPORT.parent)
    parser.add_argument("--split", choices=("primary", "replication"), default="primary",
                        help="Sample to plot when using a large-sample-study report")
    parser.add_argument("--check", action="store_true", help="Verify source counts and intervals without plotting")
    args = parser.parse_args()
    if args.check:
        report, digest = validated_report(args.report, args.split)
        print("Cycle counts and pointwise intervals verified; source SHA-256:", digest)
        for profile in report_profiles(report["variants"]):
            variant = report["variants"][profile]
            print(f"{profile}: {variant['sample_size']:,} attempts; passes 1–{variant['max_cycles']}")
    else:
        plot(args.report, args.output_directory, args.split)


if __name__ == "__main__":
    main()
