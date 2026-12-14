"""Render one progress, milestone and stock-pass account of all nine games.

The caller supplies the two reconstructed enlarged studies and their verified
milestone reports. This presentation layer checks the displayed arithmetic
against those reports; it never simulates deals, selects policies or pools
attempts from the separate evaluation cohorts.
"""

from __future__ import annotations

import math
import re


BASE_PROFILES = (
    "draw1_limited", "draw1_unlimited", "draw3_limited", "draw3_unlimited", "vegas",
)
RETURN_PROFILES = tuple(name + "_rollback" for name in BASE_PROFILES[:-1])
PROFILE_ORDER = tuple(
    profile for base in BASE_PROFILES[:-1] for profile in (base, base + "_rollback")
) + ("vegas",)
UNLIMITED_ORDER = tuple(profile for profile in PROFILE_ORDER if "_unlimited" in profile)
TARGETS = (50, 75, 90, 95, 99)
_BASE_LABELS = {
    "draw1_limited": "Draw one / four passes",
    "draw1_unlimited": "Draw one / unlimited",
    "draw3_limited": "Draw three / four passes",
    "draw3_unlimited": "Draw three / unlimited",
    "vegas": "Vegas / one pass",
}


def label(profile):
    base = profile.removesuffix("_rollback")
    return _BASE_LABELS[base] + (" / returns on" if profile.endswith("_rollback")
                                 else " / returns off")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _probability(actual, numerator, denominator, context):
    _require(type(actual) in (int, float) and math.isfinite(actual)
             and math.isclose(actual, numerator / denominator,
                              rel_tol=1e-12, abs_tol=1e-12),
             f"Inconsistent probability: {context}")


def _rate(record):
    if record is None:
        return "—"
    probability = record["win_probability"]
    if probability < 1 and round(100 * probability, 2) == 100:
        return ">99.99%"
    return f"{probability:.2%}"


def _count(record):
    if record is None:
        return "Not reached"
    value = str(record["threshold"])
    return f"Already ({value})" if record["already_at_deal"] else value


def _progress_rows(variant, kind, context):
    rows = variant["curves"][kind]["rows"]
    minimum = 0 if kind == "foundation" else 7
    _require([row["threshold"] for row in rows] == list(range(minimum, 53)),
             f"Incomplete progress thresholds: {context}/{kind}")
    previous = variant["sample_size"]
    for row in rows:
        reaching, wins = row["deals_reaching"], row["wins"]
        _require(_integer(reaching, 1) and variant["wins"] <= reaching <= previous
                 and wins == variant["wins"], f"Invalid progress counts: {context}/{kind}")
        _probability(row["win_probability"], wins, reaching, context + "/" + kind)
        previous = reaching
    _require(rows[0]["deals_reaching"] == variant["sample_size"],
             f"Missing starting cohort: {context}/{kind}")
    if kind == "foundation":
        _require(rows[-1]["deals_reaching"] == variant["wins"],
                 f"Foundation 52 must identify the wins: {context}")
    return rows


def _crossing(rows, target, kind):
    """Recheck the first crossing from integer counts, before rounding rates."""
    for index, row in enumerate(rows):
        if row["wins"] * 100 >= target * row["deals_reaching"]:
            return {
                **row, "previous": rows[index - 1] if index else None,
                "already_at_deal": index == 0,
                "already_won": kind == "foundation" and row["threshold"] == 52,
            }
    return None


def _cycle_rows(variant, context):
    cycles = variant["cycles"]
    histogram = cycles["histogram"]
    maximum = cycles["max_cycles"]
    _require(_integer(maximum, 1) and
             [row["cycles"] for row in histogram] == list(range(1, maximum + 1)),
             f"Incomplete stock-pass histogram: {context}")
    _require([row["threshold"] for row in cycles["rows"]] == list(range(1, maximum + 1)),
             f"Incomplete stock-pass thresholds: {context}")
    for item in histogram:
        _require(_integer(item["deals"]) and _integer(item["wins"])
                 and item["wins"] <= item["deals"],
                 f"Invalid stock-pass histogram: {context}")
    _require(sum(item["deals"] for item in histogram) == variant["sample_size"]
             and sum(item["wins"] for item in histogram) == variant["wins"],
             f"Stock-pass histogram does not cover the attempts: {context}")
    # Independently accumulate histogram tails; a later group can lose both
    # winners and failures, so its win rate need not be monotone.
    reached = won = 0
    for item, row in zip(reversed(histogram), reversed(cycles["rows"])):
        reached += item["deals"]
        won += item["wins"]
        _require(row["deals_reaching"] == reached and row["wins"] == won and reached > 0,
                 f"Stock-pass groups disagree with histogram: {context}")
        _probability(row["win_probability"], won, reached, context + "/cycles")
    return cycles["rows"]


def _cohort(study, milestones, profiles, returns):
    name = "Returns on" if returns else "Returns off"
    _require(study.get("complete") is True and study.get("schema_version") == 1,
             f"Incomplete enlarged study: {name}")
    _require(set(milestones["variants"]) == set(profiles)
             and milestones["target_percentages"] == list(TARGETS),
             f"Incomplete milestone study: {name}")
    for split, size_key in (("primary", "primary_sample_size_per_variant"),
                            ("replication", "replication_sample_size_per_variant")):
        data = study[split]
        _require(set(data["variants"]) == set(profiles)
                 and _integer(data["sample_size_per_variant"], 1)
                 and milestones[size_key] == data["sample_size_per_variant"],
                 f"Incomplete or inconsistent {name} {split} cohort")
        for profile in profiles:
            variant = data["variants"][profile]
            config = variant["config"]
            base = profile.removesuffix("_rollback")
            draw = 3 if base.startswith("draw3") else 1
            recycles = None if "_unlimited" in base else 0 if base == "vegas" else 3
            _require(variant["sample_size"] == data["sample_size_per_variant"]
                     and variant["test_seed"] == data["test_seed"]
                     and _integer(variant["wins"], 1)
                     and variant["wins"] <= variant["sample_size"],
                     f"Inconsistent sample: {profile}/{split}")
            _require(config["draw_count"] == draw and config["max_recycles"] == recycles
                     and config["allow_tableau_stack_splitting"] == (base != "vegas")
                     and bool(config.get("allow_foundation_to_tableau", False)) == returns,
                     f"Inconsistent rule: {profile}/{split}")
            _require(variant["exact_fallbacks"] == 0 and variant["max_steps"] == 1000,
                     f"Inconsistent attempt budget: {profile}/{split}")
            if returns:
                _require(variant.get("foundation_progress_measure") == "maximum_during_attempt",
                         "Return-enabled progress must use recorded foundation maxima")
            _probability(variant["win_probability"], variant["wins"], variant["sample_size"],
                         profile + "/" + split)

    differences = []
    agreements = fifty_agreements = 0
    for profile in profiles:
        primary = study["primary"]["variants"][profile]
        replication = study["replication"]["variants"][profile]
        saved = milestones["variants"][profile]
        _require(primary["config"] == replication["config"] == saved["config"]
                 and primary["policy"] == replication["policy"] == saved["policy"]
                 and primary["frozen_weights_sha256"] == replication["frozen_weights_sha256"]
                 and primary["sample_size"] == saved["sample_size"]
                 and replication["sample_size"] == saved["validation_sample_size"]
                 and primary["wins"] == saved["wins"]
                 and replication["wins"] == saved["validation_wins"],
                 f"Milestone policy or cohort differs: {profile}")
        for kind in ("foundation", "observed"):
            rows = {split: _progress_rows(study[split]["variants"][profile], kind,
                                         profile + "/" + split)
                    for split in ("primary", "replication")}
            records = saved["curves"][kind]["milestones"]
            _require([record["target_percent"] for record in records] == list(TARGETS),
                     f"Missing milestone targets: {profile}/{kind}")
            for record in records:
                target = record["target_percent"]
                for split in ("primary", "replication"):
                    _require(record[split] == _crossing(rows[split], target, kind),
                             f"Milestone differs from integer crossing: {profile}/{kind}/{target}/{split}")
                thresholds = [record[split]["threshold"] if record[split] else None
                              for split in ("primary", "replication")]
                same = thresholds[0] == thresholds[1]
                agreements += same
                fifty_agreements += same and target == 50
                if not same:
                    differences.append({
                        "profile": profile, "kind": kind, "target_percent": target,
                        "primary_threshold": thresholds[0], "replication_threshold": thresholds[1],
                    })
        if profile in UNLIMITED_ORDER:
            for split in ("primary", "replication"):
                _cycle_rows(study[split]["variants"][profile], profile + "/" + split)
    counts = {
        "agreements": agreements, "total_comparisons": len(profiles) * 2 * len(TARGETS),
        "fifty_percent_agreements": fifty_agreements,
        "total_fifty_percent_comparisons": len(profiles) * 2,
    }
    _require(all(milestones["summary"][key] == value for key, value in counts.items())
             and milestones["summary"]["differences"] == differences,
             f"Inconsistent milestone agreement summary: {name}")
    return {"study": study, "milestones": milestones, "counts": counts,
            "differences": differences, "name": name}


def _milestone(cohort, profile, kind, target, split="primary"):
    return next(item[split] for item in
                cohort["milestones"]["variants"][profile]["curves"][kind]["milestones"]
                if item["target_percent"] == target)


def _game_aliases(profile):
    if not profile.endswith("_rollback"):
        return ""
    old_title = _BASE_LABELS[profile.removesuffix("_rollback")] + " / foundation returns"
    # The earlier return-game subsections had automatic Markdown heading IDs.
    github_id = re.sub(r"[^\w -]", "", old_title.lower()).replace(" ", "-")
    compact_id = re.sub(r"[^a-z0-9]+", "-", old_title.lower()).strip("-")
    return "\n".join(f'<a id="{anchor}"></a>' for anchor in (github_id, compact_id)) + "\n\n"


def progress_section(old_large, return_large, old_milestones, return_milestones, table):
    """Render all nine games equally from already reconstructed evidence."""
    off = _cohort(old_large, old_milestones, BASE_PROFILES, False)
    on = _cohort(return_large, return_milestones, RETURN_PROFILES, True)
    cohorts = (off, on)
    by_profile = {profile: on if profile.endswith("_rollback") else off
                  for profile in PROFILE_ORDER}
    cohort_rows = []
    for cohort in cohorts:
        primary, replication = [cohort["study"][split] for split in ("primary", "replication")]
        cohort_rows.append((cohort["name"], f"{primary['sample_size_per_variant']:,}",
                            str(primary["test_seed"]), f"{replication['sample_size_per_variant']:,}",
                            str(replication["test_seed"])))
    summary_rows = []
    for profile in PROFILE_ORDER:
        cohort = by_profile[profile]
        variant = cohort["study"]["primary"]["variants"][profile]
        summary_rows.append((label(profile), f"{variant['win_probability']:.2%}",
                             _count(_milestone(cohort, profile, "foundation", 50)),
                             _count(_milestone(cohort, profile, "observed", 50))))
    sections = [
        "## Progress and winning chances {#progress-and-winning}\n\n"
        '<a id="foundation-return-progress"></a>\n\n'
        "The same progress measures are reported for **all nine games**, using their frozen headline players: "
        "the win-focused player in the eight draw-one and draw-three games, and the payout-focused player in Vegas. "
        "Every evaluation allows one attempt of at most 1,000 selected moves, with repeated-position avoidance and "
        "no exact-search fallback. The primary and replication samples remain separate.\n\n"
        "The returns-off and returns-on evaluations use **different deal cohorts**. Within each cohort the games "
        "share indexed deals; an off/on pair is not a paired comparison on common deals. Sample sizes below apply "
        "to each game in that cohort, not to a pooled collection of games.\n\n"
        + table(("Evaluation cohort", "Primary deals per game", "Primary seed",
                 "Replication deals per game", "Replication seed"), cohort_rows)
        + "\n\nAt threshold x, the graphs ask: **among attempts that reached at least x cards, what fraction "
        "eventually won?** Each attempt counts once at each threshold it reaches.\n\n"
        "> **Measured win rate = winning attempts reaching x ÷ all attempts reaching x.**\n\n"
        "Foundation progress means the **maximum number of cards simultaneously in foundations during the attempt** "
        "in every game. With returns off, the count never decreases, so the final count is also its maximum. With "
        "returns on, the maximum is recorded separately from the final count; returning a card does not erase a "
        "threshold already reached. This is a count of cards, not a count of promotion moves.\n\n"
        "Observed progress counts **distinct card identities actually exposed**: the initial seven face-up tableau "
        "cards, later tableau reveals, and each exposed waste top. Previously seen identities remain counted through "
        "burial, recycling and foundation returns. In draw three, a packet's other cards count only when individually "
        "exposed. This assumes perfect memory and excludes deductions about unseen identities, even though these "
        "computer policies can inspect hidden identities. Observing all 52 cards does not itself win the game.",
        "### How many cards for a 50% win rate? {#progress-milestones}\n\n"
        "Each entry is the first whole-card threshold where the measured eventual win rate reaches or exceeds 50%, "
        "taken directly from integer counts without curve fitting or interpolation.\n\n"
        + table(("Game", "Win rate before play", "Foundation maximum for ≥50%",
                 "Observed cards for ≥50%"), summary_rows)
        + "\n\n**Already** means that the player's measured rate reaches the target at the initial threshold "
        "(zero foundation cards or seven observed cards). **Not reached** means no measured threshold attained the "
        "target. The five target rates below use the same table format for every game; whole-card jumps can pass a "
        "target, so the actual measured rate is also shown.\n\n"
        "These are fixed-policy continuation rates, not optimal-play position values, human win rates or guarantees "
        "for an individual deal. Every winner reaches every card threshold, so each curve's winning numerator stays "
        "fixed as its qualifying group shrinks. Both card-count curves are therefore nondecreasing by construction. "
        "They do not measure the causal benefit of moving one more card. Connecting lines join measured points; "
        "shading shows pointwise 95% Wilson intervals. Overlapping thresholds are dependent, and these intervals do "
        "not give uncertainty bounds for a milestone's location.",
    ]
    for profile in PROFILE_ORDER:
        cohort = by_profile[profile]
        variant = cohort["study"]["primary"]["variants"][profile]
        rows = []
        for target in TARGETS:
            foundation = _milestone(cohort, profile, "foundation", target)
            observed = _milestone(cohort, profile, "observed", target)
            rows.append((f"{target}%", _count(foundation), _rate(foundation),
                         _count(observed), _rate(observed)))
        all_seen = variant["curves"]["observed"]["rows"][-1]
        sections.append(
            f"### {label(profile)} {{#progress-{profile.replace('_', '-')}}}\n\n"
            + _game_aliases(profile)
            + f"![{label(profile)}: measured eventual win rates by maximum foundation cards and distinct observed identities, "
            f"with pointwise intervals.](brute_force/results/{profile}-progress.png)\n\n"
            + table(("Target win rate", "Foundation maximum", "Win rate there",
                     "Observed cards", "Win rate there"), rows)
            + f"\n\nOf **{all_seen['deals_reaching']:,} primary attempts** that observed all 52 identities, "
            f"**{all_seen['wins']:,} eventually won ({_rate(all_seen)})**. "
            f"[Download graph SVG](brute_force/results/{profile}-progress.svg)."
        )

    sections.append(_replication_section(cohorts, by_profile, table))
    sections.append(_stock_pass_section(by_profile, table))
    sections.append(
        "### Progress data and reproduction {#progress-data}\n\n"
        "The two evaluation archives retain each threshold's denominator, win count, probability and interval. "
        "Milestone records include the preceding threshold, so crossings can be checked with integer arithmetic "
        "before percentages are rounded. Neither replication was pooled with its primary sample or used to select "
        "weights.\n\n"
        + table(("Cohort", "Study and protocol", "Milestones"), [
            ("Returns off", "[Study](brute_force/results/large-sample-study.json) · "
             "[Protocol](brute_force/results/large-sample.protocol.json)",
             "[Milestones](brute_force/results/large-sample-milestones.json)"),
            ("Returns on", "[Study](brute_force/results/rollback-large-sample-study.json) · "
             "[Protocol](brute_force/results/rollback-large-sample.protocol.json)",
             "[Milestones](brute_force/results/rollback-large-sample-milestones.json)"),
        ])
        + "\n\nFrom the repository root, each study's empirical progress and stock-pass figures can be regenerated "
        "with scripts/plot_progress.py and scripts/plot_cycles.py, passing its study JSON with --report. "
        "From original/, the large_sample_study and rollback_large_sample_study modules verify retained outcomes "
        "with --check; their corresponding large_sample_milestones modules verify the milestone records. "
        "Plotting requires Matplotlib; the empirical checks use the standard library."
    )
    return "\n\n".join(sections)


def _replication_section(cohorts, by_profile, table):
    rows, counts = [], {}
    for cohort in cohorts:
        summary = cohort["counts"]
        for key, value in summary.items():
            counts[key] = counts.get(key, 0) + value
        rows.append((cohort["name"], f"{summary['fifty_percent_agreements']} / "
                     f"{summary['total_fifty_percent_comparisons']}",
                     f"{summary['agreements']} / {summary['total_comparisons']}"))
    differences = []
    for profile in PROFILE_ORDER:
        for item in by_profile[profile]["differences"]:
            if item["profile"] == profile:
                differences.append((
                    label(profile), "Foundation maximum" if item["kind"] == "foundation" else "Observed cards",
                    f"{item['target_percent']}%",
                    item["primary_threshold"] if item["primary_threshold"] is not None else "Not reached",
                    item["replication_threshold"] if item["replication_threshold"] is not None else "Not reached",
                ))
    return (
        "### How stable are the milestones? {#progress-milestone-check}\n\n"
        '<a id="foundation-return-milestone-check"></a>\n\n'
        "Each game's frozen player is checked on its cohort's separate replication deals, without retuning. "
        "Agreement means the same first integer threshold, including a target not reached in either sample.\n\n"
        + table(("Evaluation cohort", "50% crossings agreeing", "All five targets agreeing"), rows)
        + f"\n\nAcross all nine games, **{counts['fifty_percent_agreements']} of "
        f"{counts['total_fifty_percent_comparisons']}** 50% crossings agree; across both measures and all five "
        f"targets, **{counts['agreements']} of {counts['total_comparisons']}** agree. These are **counts of "
        "comparisons**, not pooled winning attempts or a combined win probability. Each crossing still compares "
        "one game's primary sample with that same game's replication sample.\n\n"
        + (table(("Game", "Measure", "Target", "Primary threshold", "Replication threshold"), differences)
           if differences else "All measured crossings agree.")
        + "\n\nA crossing is an estimated whole-card boundary. Small sampling differences can shift it by a card. "
        "Pointwise rate intervals do not describe uncertainty in the crossing's location."
    )


def _stock_pass_section(by_profile, table):
    sections = [
        "### Stock passes in the four unlimited games {#stock-cycles}\n\n"
        '<a id="foundation-return-cycles"></a>\n\n'
        "All four unlimited games use the same reporting format below. **Pass 1 is the initial stock pass**; "
        "each actual selected recycle begins the next pass. Counts measure passes begun, not completed. Returning "
        "a foundation card is not a stock recycle.\n\n"
        "At pass k, the denominator is all attempts reaching at least that pass, and the numerator is the eventual "
        "winners among them. Earlier winners and failures both leave later groups, so these rates can rise or fall. "
        "They do not measure the benefit of granting another recycle. The graphs show primary-sample rates with "
        "pointwise intervals and qualifying counts across the full observed range; late-pass groups may be small. "
        "The tables keep primary and replication counts separate.",
    ]
    for profile in UNLIMITED_ORDER:
        study = by_profile[profile]["study"]
        variants = [study[split]["variants"][profile] for split in ("primary", "replication")]
        maxima = [variant["cycles"]["max_cycles"] for variant in variants]
        thresholds = sorted({k for k in (1, 2, 3, 4, 5, 10, 20, *maxima) if k <= max(maxima)})
        rows = []
        for threshold in thresholds:
            row = [str(threshold)]
            for variant in variants:
                points = variant["cycles"]["rows"]
                point = points[threshold - 1] if threshold <= len(points) else None
                row.extend((f"{point['deals_reaching']:,}", _rate(point)) if point else ("0", "—"))
            rows.append(row)
        sections.append(
            f"#### {label(profile)} {{#stock-cycles-{profile.replace('_', '-')}}}\n\n"
            + table(("Pass begun", "Primary attempts", "Primary win rate",
                     "Replication attempts", "Replication win rate"), rows)
        )
    for returns, stem in ((False, "unlimited-cycle-progress"),
                          (True, "rollback-unlimited-cycle-progress")):
        status = "on" if returns else "off"
        sections.append(
            f"**Returns {status}: unlimited draw one and draw three, primary samples.**\n\n"
            f"![Returns {status}: both unlimited games' measured eventual win rates and qualifying attempt counts "
            f"by stock pass begun.](brute_force/results/{stem}.png)\n\n"
            f"[Download graph SVG](brute_force/results/{stem}.svg)."
        )
    return "\n\n".join(sections)
