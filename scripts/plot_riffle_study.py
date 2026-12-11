#!/usr/bin/env python3
"""Plot saved riffle-study counts with sampling and computational uncertainty.

No simulation, fitting, or smoothing occurs. --output is a filename stem;
both PNG and SVG are written. Use --connect for a thin straight visual guide.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "original/brute_force/results/riffle-study/summary.json"
DEFAULT_OUTPUT = DEFAULT_REPORT.parent / "solvability-vs-riffles"
RULES = "klondike: draw3, unlimited redeals, no foundation rollback"


def validated_report(path):
    """Derive every plotted value from counts, preserving unresolved deals."""
    raw = path.read_bytes()
    report = json.loads(raw)
    protocol = report["protocol"]
    if protocol["rules"] != RULES:
        raise ValueError("Expected draw-three, unlimited-redeal, no-rollback rules")
    rows = report["rows"]
    if len(rows) != 11 or sorted(row["shuffles"] for row in rows) != list(range(11)):
        raise ValueError("Expected one row for each shuffle count 0 through 10")
    plotted = []
    for row in sorted(rows, key=lambda row: row["shuffles"]):
        n = row["shuffles"]
        count, wins, losses, unknown = (
            row[key] for key in ("sample_size", "wins", "losses", "unresolved")
        )
        if any(type(value) is not int or value < 0 for value in (count, wins, losses, unknown)):
            raise ValueError(f"Invalid outcome counts at n={n}")
        if count < 1 or count != wins + losses + unknown or (n == 0 and count != 1):
            raise ValueError(f"Invalid sample size at n={n}")
        lower, upper = wins / count, (wins + unknown) / count
        midpoint = (lower + upper) / 2
        # p(1-p) is maximized at 1/2, or the nearest endpoint of [lower,upper].
        most_variable = min(upper, max(lower, .5))
        sigma = 0.0 if n == 0 else math.sqrt(most_variable * (1 - most_variable) / count)
        for key, expected in (("sample_lower_bound", lower), ("sample_upper_bound", upper)):
            if key in row and not math.isclose(row[key], expected, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError(f"Saved {key} disagrees with outcome counts at n={n}")
        plotted.append({"n": n, "count": count, "wins": wins, "losses": losses,
                        "unknown": unknown, "lower": lower, "upper": upper,
                        "value": midpoint, "sigma": sigma, "exact": n == 0 and unknown == 0})
    return report, plotted, hashlib.sha256(raw).hexdigest()


def deck_caption(protocol):
    mirrored = tuple(range(26)) + tuple(range(51, 38, -1)) + tuple(range(38, 25, -1))
    if tuple(protocol.get("top_to_bottom_new_deck", ())) == mirrored:
        return "New deck, top to bottom: A♣–K♣, A♦–K♦, K♥–A♥, K♠–A♠."
    if tuple(protocol.get("top_to_bottom_new_deck", ())) == tuple(range(52)):
        return "New deck, top to bottom: A♣–K♣, A♦–K♦, A♠–K♠, A♥–K♥."
    return "The full starting deck order is recorded in the source report."


def plot(report_path, output, connect=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import PercentFormatter

    report, rows, digest = validated_report(report_path)
    paper, ink, muted = "#fcfbf8", "#23333e", "#596772"
    blue, amber, grid = "#176b87", "#ce8a24", "#dce2e4"
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "text.parse_math": False,
        "text.color": ink, "axes.labelcolor": ink, "xtick.color": muted,
        "ytick.color": muted, "svg.hashsalt": "solitaire-riffle-study",
    })
    fig = plt.figure(figsize=(11.7, 7.6), facecolor=paper)
    fig.text(.085, .947, "Solvability after riffle shuffling a new deck", fontsize=21, weight="bold")
    fig.text(.085, .902, "Thoughtful Klondike · draw three · unlimited redeals · no foundation rollback",
             color=muted, fontsize=11.2)
    ax = fig.add_axes((.085, .275, .875, .51), facecolor=paper)

    unresolved = [row for row in rows if row["unknown"]]
    resolved = [row for row in rows if not row["unknown"]]
    zoomed = min(row["lower"] for row in rows) >= .70
    y_min, y_max = (.70 if zoomed else 0.0), 1.02
    ax.set(xlim=(-.42, 10.42), ylim=(y_min, y_max), xticks=range(11),
           xlabel="Number of riffle shuffles before dealing", ylabel="Solvable deals")
    ax.xaxis.labelpad = 12
    ax.yaxis.labelpad = 12
    ax.set_yticks([.70, .75, .80, .85, .90, .95, 1.0] if zoomed else [0, .2, .4, .6, .8, 1.0])
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=grid, linewidth=.7)
    ax.tick_params(axis="both", length=0, pad=8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(grid)

    if connect:
        ax.plot([row["n"] for row in rows], [row["value"] for row in rows],
                color=blue, linewidth=.8, alpha=.35, zorder=1)
    for row in unresolved:
        x, lower, upper = row["n"], row["lower"], row["upper"]
        ax.vlines(x, lower, upper, color=amber, alpha=.65, linewidth=5, zorder=2)
        ax.hlines([lower, upper], x-.055, x+.055, color=amber, linewidth=1.2, zorder=2)

    errorbars = ax.errorbar([row["n"] for row in rows], [row["value"] for row in rows],
                           yerr=[row["sigma"] for row in rows], fmt="none", ecolor=blue,
                           elinewidth=1.5, capsize=4.8, capthick=1.4, zorder=4)
    for subset, face in ((resolved, blue), (unresolved, paper)):
        if subset:
            ax.scatter([row["n"] for row in subset], [row["value"] for row in subset],
                       s=43, facecolor=face, edgecolor=blue, linewidth=1.5, zorder=5)

    label_pad = (y_max-y_min) * .018
    for row in rows:
        label = f'N={row["count"]:,}' + (" · exact" if row["exact"] else "")
        # Labels sit above both sources of uncertainty, with no leader lines.
        y = row["upper"] + row["sigma"] + label_pad
        ax.text(row["n"], y, label, ha="center", va="bottom", color=muted, fontsize=8.5,
                bbox={"facecolor": paper, "edgecolor": "none", "pad": 1.0})

    handles, labels = [], []
    if resolved:
        handles.append(Line2D([], [], marker="o", linestyle="none", markerfacecolor=blue,
                              markeredgecolor=blue, markersize=6))
        labels.append("Resolved proportion")
    if unresolved:
        handles.append(Line2D([], [], marker="o", linestyle="none", markerfacecolor=paper,
                              markeredgecolor=blue, markeredgewidth=1.5, markersize=6))
        labels.append("Midpoint of unresolved range")
    handles.append(errorbars)
    labels.append("±1 sampling SD" + (" (maximum over range)" if unresolved else ""))
    if unresolved:
        handles.append(Line2D([], [], color=amber, alpha=.7, linewidth=5))
        labels.append("Computational uncertainty")
    ax.legend(handles, labels, loc="lower left", bbox_to_anchor=(-.015, 1.045),
              ncol=2, frameon=False, fontsize=9.5, columnspacing=2.4, handletextpad=.7)

    if unresolved:
        explanation = (
            "Blue whiskers: ±1 binomial standard error, maximized over the possible sample proportions. "
            "The unshuffled deck has zero sampling error.\n"
            "Amber: confirmed wins/N to (wins + unresolved)/N. Hollow markers are interval midpoints, "
            "not resolved solvability estimates."
        )
    else:
        explanation = (
            "Blue whiskers: ±1 binomial standard error √[p̂(1−p̂)/N]. "
            "The single unshuffled deck is exact and has zero sampling error.\n"
            "All sampled deals have a resolved winning or losing classification."
        )
    if connect:
        explanation += " Straight segments are a visual guide only."
    fig.text(.085, .155, explanation, fontsize=9, color=muted, linespacing=1.65, va="top")
    fig.text(.085, .076, deck_caption(report["protocol"]), fontsize=9, color=muted)
    fig.text(.085, .045, "Forward Gilbert–Shannon–Reeds riffles · standard row-by-row deal · independent samples at each positive shuffle count",
             fontsize=9, color=muted)

    output = output.with_suffix("") if output.suffix.lower() in (".png", ".svg") else output
    output.parent.mkdir(parents=True, exist_ok=True)
    description = (
        "Thoughtful Klondike solvability after 0–10 forward GSR riffles. "
        "Blue bars are one sampling standard deviation, maximized over unresolved bounds; "
        "amber spans are separate computational uncertainty; hollow markers are interval midpoints. "
        "Source JSON SHA-256: " + digest
    )
    for suffix in ("png", "svg"):
        metadata = {"Title": "Solvability after riffle shuffling", "Description": description}
        if suffix == "svg":
            metadata["Date"] = None
        fig.savefig(Path(str(output) + "." + suffix), dpi=200, facecolor=paper, metadata=metadata)
    plt.close(fig)
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output filename stem (PNG and SVG)")
    parser.add_argument("--connect", action="store_true", help="Add straight thin segments as a visual guide")
    parser.add_argument("--check", action="store_true", help="Validate all plotted statistics without rendering")
    args = parser.parse_args()
    if args.check:
        _, _, digest = validated_report(args.report)
    else:
        digest = plot(args.report, args.output, args.connect)
    print("Riffle-study plotted counts and sampling errors verified; source SHA-256:", digest)


if __name__ == "__main__":
    main()
