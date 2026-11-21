#!/usr/bin/env python3
"""Plot the saved Vegas payout PMF; requires matplotlib (only for this figure).

Reads large-sample-study.json by default; archived vegas-earnings.json can be
selected with --report. No simulation or fitting occurs.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

from plot_progress import save_figure


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "original/brute_force/results/vegas-earnings.json"
CURRENT_REPORT = DEFAULT_REPORT.with_name("large-sample-study.json")


def dollars(value, decimals=0):
    return ("−" if value < 0 else "+" if value > 0 else "") + f"${abs(value):.{decimals}f}"


def validated_report(report_path, split="primary"):
    raw = report_path.read_bytes()
    report = json.loads(raw)
    if report["schema_version"] != 1:
        raise ValueError("Expected schema 1 Vegas earnings")
    if "primary" in report:
        if split not in ("primary", "replication"):
            raise ValueError("Choose a primary or replication sample")
        variant = report[split]["variants"]["vegas"]
        row = variant["earnings"]
        if (variant["policy"] != "profit" or variant["sample_size"] != row["sample_size"]
                or variant["wins"] != row["events"]["full_win"]["count"]):
            raise ValueError("Vegas earnings do not match the selected player outcomes")
        report = {"schema_version": 1, "source_split": split,
                  "config": variant["config"], "policies": {"profit": row}}
    config = report["config"]
    if (config["draw_count"] != 1 or config["max_recycles"] != 0
            or config["allow_tableau_stack_splitting"] is not False):
        raise ValueError("Expected single-pass, draw-one, no-splitting Vegas rules")
    row = report["policies"]["profit"]
    sample, pmf = row["sample_size"], row["pmf"]
    if type(sample) is not int or sample < 1 or len(pmf) != 53:
        raise ValueError("Expected a positive sample and all 53 possible payouts")

    def equal(actual, expected, label):
        if not math.isfinite(actual) or not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("Incorrect Vegas statistic: " + label)

    cumulative = 0
    for cards, outcome in enumerate(pmf):
        count = outcome["count"]
        if (type(count) is not int or count < 0
                or outcome["foundation_cards"] != cards or outcome["net_dollars"] != 5*cards-52):
            raise ValueError("Invalid discrete Vegas payout")
        cumulative += count
        equal(outcome["probability"], count/sample, "payout probability")
        equal(outcome["cumulative_probability"], cumulative/sample, "cumulative probability")
    if cumulative != sample:
        raise ValueError("Vegas payout counts do not add up to the sample size")
    counts = [outcome["count"] for outcome in pmf]
    mean = sum(outcome["count"]*outcome["net_dollars"] for outcome in pmf)/sample
    equal(row["mean_net_dollars"], mean, "mean return")
    cumulative = 0
    for cards, count in enumerate(counts):
        cumulative += count
        if 2*cumulative >= sample:
            equal(row["median_net_dollars"], 5*cards-52, "median return")
            break
    event_counts = {"profit": sum(counts[11:]), "loss": sum(counts[:11]),
                    "full_win": counts[52], "full_loss": counts[0]}
    z = 1.959963984540054
    for event, count in event_counts.items():
        record = row["events"][event]
        if type(record["count"]) is not int or record["count"] != count:
            raise ValueError("Incorrect Vegas event count: " + event)
        probability = count/sample
        equal(record["probability"], probability, event+" probability")
        denominator = 1+z*z/sample
        center = (probability+z*z/(2*sample))/denominator
        half = z*math.sqrt(probability*(1-probability)/sample+z*z/(4*sample*sample))/denominator
        equal(record["wilson_95_ci"][0], max(0, center-half), event+" lower interval")
        equal(record["wilson_95_ci"][1], min(1, center+half), event+" upper interval")
    return report, hashlib.sha256(raw).hexdigest()


def plot(report_path, output, split="primary"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    report, digest = validated_report(report_path, split)
    row = report["policies"]["profit"]
    pmf = row["pmf"]
    x = [p["net_dollars"] for p in pmf]
    y = [p["probability"] for p in pmf]
    paper, ink, muted, green, red = "#faf9f5", "#1f3028", "#637067", "#244f3e", "#a84d39"
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "text.parse_math": False,
        "text.color": ink, "axes.labelcolor": ink, "xtick.color": muted,
        "ytick.color": muted, "svg.hashsalt": "solitaire-vegas-earnings",
    })
    fig = plt.figure(figsize=(11.5, 7.0), facecolor=paper)
    fig.text(.08, .94, "Vegas: the distribution of net earnings", fontsize=21, weight="bold")
    fig.text(.08, .895, "Payout-focused computer policy · one attempt per deal · full information", color=muted, fontsize=11)
    cards = [
        ("MEAN NET RETURN", dollars(row["mean_net_dollars"], 2)),
        ("MEDIAN NET RETURN", dollars(row["median_net_dollars"])),
        ("CHANCE OF A PROFIT", f"{row['events']['profit']['probability']:.2%}"),
    ]
    for xpos, (label, value) in zip((.08, .39, .70), cards):
        fig.text(xpos, .822, label, color=muted, fontsize=9, weight="bold")
        fig.text(xpos, .768, value, fontsize=24, color=ink)

    ax = fig.add_axes((.08, .22, .87, .47), facecolor=paper)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#d8ddd4", linewidth=.65)
    ax.bar(x, y, width=3.7, color=[red if v < 0 else green for v in x], zorder=3)
    ax.axvline(0, color=muted, linewidth=.9, linestyle=(0, (3, 4)))
    ax.set_xlim(-58, 216)
    ax.set_ylim(0, max(y) * 1.20)
    ax.set_ylabel("Share of deals", labelpad=11)
    ax.set_xlabel("Net earnings after the $52 entry cost", labelpad=13)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ticks = [-52, -27, -2, 23, 48, 73, 98, 123, 148, 173, 208]
    ax.set_xticks(ticks, [dollars(v) for v in ticks], fontsize=10)
    ax.tick_params(axis="both", length=0, pad=8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#d8ddd4")
    ax.text(-28, max(y) * 1.115, f"Lose money: {row['events']['loss']['probability']:.2%}", ha="center", color=red, fontsize=10)
    ax.annotate(
        f"All 52 cards home\n+$208 · {row['events']['full_win']['probability']:.2%}",
        xy=(208, y[-1]), xytext=(137, max(y) * .66), fontsize=11, color=green,
        arrowprops={"arrowstyle": "-", "color": green, "connectionstyle": "angle,angleA=0,angleB=90,rad=7"},
        linespacing=1.6,
    )
    fig.text(.08, .105, "Each bar is one possible payout: $5 × foundation cards − $52. Zero is not a possible result.", fontsize=10, color=muted)
    fig.text(.08, .071, f"{row['sample_size']:,} held-out deals · draw one · one stock pass · whole-run tableau transfers only", fontsize=10, color=muted)
    fig.text(.08, .037, "Measured algorithm performance; hidden cards are available to this model. Human play was not tested.", fontsize=9, color=muted)
    output.parent.mkdir(parents=True, exist_ok=True)
    sample = report.get("source_split", "original")
    description = f"Full 53-outcome PMF for frozen Vegas profit policy; {sample} sample. Source JSON SHA-256: " + digest
    save_figure(fig, output, description)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=CURRENT_REPORT)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT.with_suffix(""), help="Output stem (PNG and SVG)")
    parser.add_argument("--split", choices=("primary", "replication"), default="primary",
                        help="Sample to plot when using a large-sample-study report")
    parser.add_argument("--check", action="store_true", help="Verify plotted statistics without plotting")
    args = parser.parse_args()
    if args.check:
        _, digest = validated_report(args.report, args.split)
        print("Vegas payout probabilities and plotted statistics verified; source SHA-256:", digest)
    else:
        plot(args.report, args.output, args.split)


if __name__ == "__main__":
    main()
