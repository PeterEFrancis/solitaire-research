"""Render measured progress milestones in the public guide, without fitted curves."""
import json

from cycle_guide import cycle_section


def progress_section(results, profiles, table, large=None):
    from brute_force.large_sample_milestones import build_report as milestone_report

    if large is None:
        raise ValueError("The public progress section requires the verified enlarged study")
    study, replication = large["primary"], large["replication"]
    primary_n = study["sample_size_per_variant"]
    replication_n = replication["sample_size_per_variant"]
    milestones = json.loads((results / "large-sample-milestones.json").read_text())
    if milestones != milestone_report(results_dir=results, study=large):
        raise ValueError("Progress milestones differ from retained enlarged outcomes")

    def point(variant, kind, threshold):
        return next(row for row in variant["curves"][kind]["rows"] if row["threshold"] == threshold)

    def crossing(profile, kind, target):
        return next(row for row in milestones["variants"][profile]["curves"][kind]["milestones"]
                    if row["target_percent"] == target)

    def count(record):
        if record is None:
            return "Not reached"
        value = str(record["threshold"])
        return f"Already ({value})" if record["already_at_deal"] else value

    def rate(record):
        if record is None:
            return "—"
        probability = record["win_probability"]
        if probability < 1 and round(100 * probability, 2) == 100:
            return ">99.99%"
        return f"{probability:.2%}"

    summary = []
    for profile, (label, *_rules) in profiles.items():
        variant = study["variants"][profile]
        summary.append((label, f"{variant['wins'] / variant['sample_size']:.2%}",
                        count(crossing(profile, "foundation", 50)["primary"]),
                        count(crossing(profile, "observed", 50)["primary"])))
    sections = [
        "## Progress and winning chances {#progress-and-winning}\n\n"
        "This section covers **all five variants**, using the same selected single-attempt players as the main results: "
        "the win-focused player for draw one and draw three, and the payout-focused player for Vegas. The primary statistics "
        f"use **{primary_n:,} new held-out deals per variant**, with a separate {replication_n:,}-deal replication. "
        "The players and their move budgets were frozen before these runs. We recorded foundation counts, card observations, "
        "and stock cycles on the same attempts. No player was retuned.\n\n"
        "At a threshold x, each graph asks: **among attempts that reached at least x cards, what fraction eventually won?** "
        "Each deal counts once per threshold, regardless of how long it stayed there. These are fixed-policy continuation "
        "rates; they do not determine whether a different continuation could win.\n\n"
        "> **Measured win rate = winning attempts reaching x ÷ all attempts reaching x.**\n\n"
        "The left graph counts foundation cards. The right counts **distinct cards actually observed**: the initial seven "
        "face-up tableau cards, later tableau reveals, and each exposed waste top. Previously seen cards remain counted "
        "through burial and recycling, and cards in foundations remain counted. In draw three, the other cards in a newly "
        "drawn packet are not counted until individually exposed. This assumes perfect memory and excludes deductions about "
        "unseen identities and the model's ability to peek. It measures what has been exposed during the attempt, even though "
        "the computer policy itself has access to hidden identities.\n\n"
        "All these games forbid foundation returns, so foundation counts never decrease. Cumulative observed counts never "
        "decrease either. The maximum reached can therefore be read from the final count. At 52 foundation cards the game "
        "is already won; observing all 52 cards is a different milestone.",
        "### How many cards for a 50% win rate? {#progress-milestones}\n\n"
        "These are the **first whole-card thresholds** where the measured eventual win rate reaches or exceeds 50%. "
        "They are taken directly from the recorded attempts, without curve fitting or interpolation.\n\n"
        + table(("Variant", "Win rate before play", "Foundation cards for ≥50%", "Observed cards for ≥50%"), summary)
        + "\n\n**Already** means that this player's win rate exceeds 50% from the initial deal, with zero foundation cards "
        "and seven observed cards. It does not mean that every starting position is more likely than not to win. "
        "The tables below also give the 75%, 90%, 95%, and 99% milestones. Because cards come in whole numbers, the "
        "measured rate can jump past the target; we report the actual rate alongside the count. **Not reached** means "
        "that even the last measured threshold did not attain the target.\n\n"
        "**These are conditional comparisons, not causal effects.** Every winner reaches every card-count threshold, so the "
        "numerator stays fixed while the qualifying group shrinks. Both card-count graphs must be nondecreasing by construction. "
        "These statistics are not human win rates, optimal-play probabilities, or guarantees for individual positions. "
        "The plotted points are empirical rates; connecting lines only join adjacent measured points. Shading shows pointwise "
        "95% Wilson intervals. Overlapping thresholds are not independent, and these bands are not confidence intervals "
        "for the milestone's location.",
    ]
    for profile, (label, *_rules) in profiles.items():
        variant = study["variants"][profile]
        rows = []
        for target in (50, 75, 90, 95, 99):
            foundation = crossing(profile, "foundation", target)["primary"]
            observed = crossing(profile, "observed", target)["primary"]
            rows.append((f"{target}%", count(foundation), rate(foundation), count(observed), rate(observed)))
        all_seen = point(variant, "observed", 52)
        sections.append(
            f"### {label} {{#progress-{profile.replace('_', '-')}}}\n\n"
            f"![{label}: measured eventual win rates against foundation cards and distinct observed cards, with pointwise intervals.]"
            f"(brute_force/results/{profile}-progress.png)\n\n"
            + table(("Target win rate", "Foundation cards", "Win rate there", "Observed cards", "Win rate there"), rows)
            + f"\n\nOf **{all_seen['deals_reaching']:,} attempts** that observed all 52 cards, "
            f"**{all_seen['wins']:,} eventually won ({rate(all_seen)})**. "
            f"[Download graph SVG](brute_force/results/{profile}-progress.svg)."
        )
    sections.append(cycle_section(results, table, large=large))
    summary = milestones["summary"]
    changes = []
    for item in summary["differences"]:
        changes.append((profiles[item["profile"]][0],
                        "Foundation cards" if item["kind"] == "foundation" else "Observed cards",
                        f"{item['target_percent']}%", str(item["primary_threshold"]) if item["primary_threshold"] is not None else "Not reached",
                        str(item["replication_threshold"]) if item["replication_threshold"] is not None else "Not reached"))
    changed = summary["differences"]
    finite_changes = [abs(item["primary_threshold"] - item["replication_threshold"])
                      for item in changed if item["primary_threshold"] is not None
                      and item["replication_threshold"] is not None]
    stability_note = "All measured milestones agree between the two samples."
    if changed:
        stability_note = "The changed milestones are listed below."
        if len(finite_changes) == len(changed):
            largest = max(finite_changes)
            stability_note += f" The largest change is {largest} card" + ("." if largest == 1 else "s.")
    example = next((item for item in changed if item["target_percent"] == 50
                    and item["primary_threshold"] is not None and item["replication_threshold"] is not None),
                   {"profile": "vegas", "kind": "foundation", "target_percent": 50})
    example_crossing = crossing(example["profile"], example["kind"], example["target_percent"])
    example_threshold = min(example_crossing[split]["threshold"] for split in ("primary", "replication"))
    example_rates = [point(data["variants"][example["profile"]], example["kind"], example_threshold)["win_probability"]
                     for data in (study, replication)]
    example_measure = "foundation cards" if example["kind"] == "foundation" else "observed cards"
    sections.extend([
        "### How stable are these milestones? {#progress-milestone-check}\n\n"
        f"We also ran the same frozen players on **{replication_n:,} separate fresh deals per variant**, using the same "
        "indexed deals across variants and the same 1,000-move limit. These were model-only attempts, with no exact-search fallback. "
        "These additional attempts provide a separate check; they are not pooled into the primary tables.\n\n"
        f"The 50% milestone agrees in **{summary['fifty_percent_agreements']} of "
        f"{summary['total_fifty_percent_comparisons']} comparisons**. Across all five targets and both card counts, "
        f"**{summary['agreements']} of {summary['total_comparisons']} entries agree**, including targets not reached in either "
        "sample. " + stability_note + "\n\n"
        + (table(("Variant", "Progress measure", "Target", f"Primary {primary_n:,} deals",
                  f"Separate {replication_n:,} deals"), changes) if changes else "")
        + f"\n\nTreat a milestone as an estimated crossing, not a sharp boundary. For example, {profiles[example['profile']][0]} "
        f"has a measured {example_rates[0]:.4%} win rate at {example_threshold} {example_measure} in the primary sample "
        f"and {example_rates[1]:.4%} in the separate sample. Their first {example['target_percent']}% crossings are "
        f"{example_crossing['primary']['threshold']} and {example_crossing['replication']['threshold']} cards, respectively. "
        "A small sampling change can move the first whole-card threshold.",
        "### Data and reproduction\n\n"
        "The [enlarged study data](brute_force/results/large-sample-study.json) includes every threshold's denominator, "
        "win count, probability, and interval. The [milestone records](brute_force/results/large-sample-milestones.json) "
        "retain each crossing and the immediately preceding threshold, with the corresponding rates and sample counts. "
        "A crossing is checked using integer counts before rounding percentages. "
        "The [enlarged-run protocol](brute_force/results/large-sample.protocol.json) fixes the samples, seeds, policies, "
        "and move budget. Per-batch outcomes and hashes allow every statistic to be reconstructed. Primary and replication "
        "samples are separate; neither was used to select weights. The original engine source is preserved.\n\n"
        "From `original/`, verify with `python3 -m brute_force.large_sample_study --check` and "
        "`python3 -m brute_force.large_sample_milestones --check`. From the repository root, regenerate empirical figures "
        "with `python3 scripts/plot_progress.py --report original/brute_force/results/large-sample-study.json` (Matplotlib)."
    ])
    return "\n\n".join(sections)
