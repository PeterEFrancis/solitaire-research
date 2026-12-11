"""Render the separately trained foundation-return extension of the study.

All values come from completed frozen selections and independently reconstructed
retained outcomes supplied by the caller. This module never invents performance
for a new rule or extrapolates from its no-return counterpart.
"""

from __future__ import annotations


ROLLBACK_PROFILES = {
    "draw1_limited_rollback": ("Draw one / four passes / foundation returns", 1, 3, True),
    "draw1_unlimited_rollback": ("Draw one / unlimited / foundation returns", 1, None, True),
    "draw3_limited_rollback": ("Draw three / four passes / foundation returns", 3, 3, True),
    "draw3_unlimited_rollback": ("Draw three / unlimited / foundation returns", 3, None, True),
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _percent(value, digits=4):
    return f"{100 * value:.{digits}f}%"


def _interval(values):
    return " to ".join(f"{100 * value:.3f}" for value in values) + "%"


def _paired_interval(values):
    return " to ".join(f"{value:+.4f}".replace("-", "−") for value in values)


def _crossing(milestones, profile, kind, target, split="primary"):
    rows = milestones["variants"][profile]["curves"][kind]["milestones"]
    selected = [row for row in rows if row["target_percent"] == target]
    _require(len(selected) == 1, f"Missing or duplicated rollback milestone: {profile}/{kind}/{target}")
    return selected[0][split]


def _count(record):
    if record is None:
        return "Not reached"
    threshold = str(record["threshold"])
    return f"Already ({threshold})" if record["already_at_deal"] else threshold


def _rate(record):
    if record is None:
        return "—"
    probability = record["win_probability"]
    return ">99.99%" if probability < 1 and round(100 * probability, 2) == 100 else _percent(probability, 2)


def validate_inputs(records, large, milestones):
    expected = set(ROLLBACK_PROFILES)
    _require(set(records["selected-policies"]["variants"]) == expected,
             "Foundation-return extension must contain all four non-Vegas games")
    for split in ("primary", "replication"):
        _require(set(large[split]["variants"]) == expected, f"Incomplete rollback {split} sample")
        size = large[split]["sample_size_per_variant"]
        _require(type(size) is int and size > 0, "Invalid rollback sample size")
        for profile in expected:
            row = large[split]["variants"][profile]
            _require(row["sample_size"] == row["scorecard"]["sample_size"] == size,
                     "Rollback headline and scorecard sample sizes differ")
            for policy in (row, row["scorecard"]):
                _require(policy["config"].get("allow_foundation_to_tableau") is True,
                         f"Missing foundation-return permission: {profile}")
                _require(policy.get("foundation_progress_measure") == "maximum_during_attempt",
                         "Rollback progress must use recorded maxima, not terminal foundation cards")
    _require(set(milestones["variants"]) == expected, "Missing rollback milestone variants")


def rollback_section(records, large, milestones, table, simple, *, prefix="rollback-study"):
    """Build the additive public section while keeping all original evidence."""
    validate_inputs(records, large, milestones)
    options, seeds = records["protocol"]["options"], records["protocol"]["seeds"]
    frozen = records["selected-policies"]["variants"]
    confirmation = records["confirmation"]["variants"]
    first, second = large["primary"], large["replication"]
    n, replication_n = first["sample_size_per_variant"], second["sample_size_per_variant"]
    rules, results, coefficients, cutoffs, comparisons, returns = [], [], [], [], [], []
    baselines, gains, model_sizes = [], [], []
    for profile, (label, draw, recycles, _splitting) in ROLLBACK_PROFILES.items():
        current, repeated = first["variants"][profile], second["variants"][profile]
        rules.append((label, draw, "Unlimited" if recycles is None else recycles + 1, "Allowed", "Allowed"))
        results.append((label, f"{current['wins']:,}", _percent(current["win_probability"]),
                        _interval(current["win_wilson_95_ci"]), _percent(repeated["win_probability"]),
                        _percent(current["scorecard"]["win_probability"]),
                        _interval(current["scorecard"]["win_wilson_95_ci"]),
                        _percent(repeated["scorecard"]["win_probability"])))
        policy = frozen[profile]["policies"]["simple_eight"]
        coefficients.append((label, *(f"{policy[name]:.17g}".replace("-", "−") for name in simple.values())))
        cutoffs.append((label, f"{current['cutoffs']:,}", f"{current['scorecard']['cutoffs']:,}", f"{n:,}"))
        returns.append((label, _percent(current["foundation_return_attempts"] / n),
                        f"{current['foundation_return_moves'] / n:.4f}",
                        _percent(current["peak_exceeds_final_attempts"] / n)))
        evaluations = confirmation[profile]["evaluations"]
        stage8, simple_start = (evaluations[name] for name in ("stage8_baseline", "simple_eight_baseline"))
        baselines.append((label, _percent(stage8["win_rate"]), _interval(stage8["win_rate_wilson_95_ci"]),
                          _percent(simple_start["win_rate"]), _interval(simple_start["win_rate_wilson_95_ci"])))
        model_sizes.append((label, sum(value != 0 for value in frozen[profile]["policies"]["full"].values()),
                            sum(value != 0 for value in frozen[profile]["policies"]["visible"].values()),
                            sum(value != 0 for value in policy.values()), len(frozen[profile]["portfolio"])))
        for family in ("full", "visible", "simple_eight", "portfolio"):
            row = evaluations[family]
            attempts = str(row.get("attempts_per_deal", 1))
            comparisons.append((label, family, attempts, _percent(row["win_rate"]),
                                _interval(row["win_rate_wilson_95_ci"])))
            key = ("paired_vs_selected_full" if family == "portfolio" else
                   "paired_vs_simple_baseline" if family == "simple_eight" else "paired_vs_stage8")
            baseline = "Selected full" if family == "portfolio" else "Starting eight-feature" if family == "simple_eight" else "Stage 8 vector"
            pair = row[key]
            gains.append((label, f"{family} vs {baseline}", f"{pair['net_wins']:+,}",
                          f"{pair['delta_percentage_points']:+.4f}".replace("-", "−"),
                          _paired_interval(pair["paired_normal_95_ci_percentage_points"])))
    counts = [records["training"]["variants"][profile]["training_evaluations"] for profile in ROLLBACK_PROFILES]
    sections = [
        "## Foundation returns: four additional games {#foundation-returns}\n\n"
        "Each non-Vegas rule now also has a version allowing a card to move **from a foundation back to the tableau**, "
        "often called *worrying back* or *foundation rollback*. Only the top card of a nonempty foundation may return. "
        "It must build on an exposed opposite-colour card one rank higher, or be a King placed into an empty column. "
        "Its foundation height decreases by one. A foundation cannot supply an entire run, and a returned card cannot "
        "be placed in the stock or waste. Vegas keeps its original rules.\n\n"
        + table(("Variant", "Cards per draw", "Maximum stock passes", "Splitting face-up runs", "Foundation → tableau"), rules)
        + "\n\nThe four versions retain the same 52 cards, seven starting columns, and reveal rules as their counterparts. "
        "Four passes still means the initial pass plus three recycles. Allowing another legal move cannot reduce optimal "
        "winnability, but it can change or worsen a particular greedy player's choices. These results evaluate newly "
        "selected policies; they do not isolate a causal effect of the rule alone.",
        "### Foundation-return players on held-out deals {#foundation-return-results}\n\n"
        f"Each headline row uses a **newly trained win-focused full-information player**, with one attempt on each of "
        f"**{n:,} primary deals**. The eight-feature player was separately retuned using the same feature identities. "
        f"Both frozen players also face **{replication_n:,} separate replication deals**. Replication is reported separately, "
        "without pooling or selecting weights from its results.\n\n"
        + table(("Variant", "Headline wins", "Headline win rate", "95% interval", "Separate check",
                 "Eight-feature win rate", "95% interval", "Separate check"), results)
        + "\n\nThese are policy win rates, not exact solvability probabilities. Wilson intervals are pointwise sampling "
        "intervals under the seeded-shuffle Monte Carlo interpretation. The new policies have access to foundation "
        "returns throughout training and evaluation. The original five rows retain their original frozen policies and "
        "outcomes. Different rule permissions and independently selected weights both affect comparisons.\n\n"
        "Permission to return a card does not mean a player chooses to do so on every deal. The following primary-sample "
        "headline telemetry counts actual selected return moves, including unsuccessful attempts. **Mean returns** includes "
        "the zero-return attempts and can exceed one. **Ending below maximum** counts attempts whose final foundation "
        "occupancy was lower than an earlier maximum; this is why progress graphs need separately recorded peaks.\n\n"
        + table(("Variant", "Headline: attempts using ≥1 return", "Mean returns per attempt", "Ending below maximum foundation count"), returns),
        "### Eight-feature scorecards with foundation returns {#foundation-return-scorecards}\n\n"
        "Use the same eight [feature definitions](#a-scorecard-for-each-rule), with the following separately selected weights. "
        "A legal **foundation → tableau move has B = 1**: it puts one card onto the tableau. For that move, S, R, D, W, H, "
        "C, and P are zero, so its score in this compact model is simply the row's **B coefficient**. It is not a foundation "
        "promotion, a waste play, a stock action, a reveal, or a productive tableau-to-tableau transfer. The full model can "
        "also score the destination and the resulting opportunities. In those larger models, "
        "[signed foundation progress](#feature-foundation-move) is +1 for a promotion and −1 for a return. "
        "A positive weight discourages returns rather than banning them; other feature contributions can outweigh it.\n\n"
        + table(("Variant", "S", "R", "B", "D", "W", "H", "C", "P"), coefficients)
        + "\n\nThe larger models retain the same 42 feature slots. The table counts selected nonzero coefficients, "
        "rather than treating every available feature as active. Visible-only models restrict which feature identities "
        "can receive nonzero weights, and the compact model uses the fixed eight terms above. The full coefficient maps "
        "are retained in the selected-policy artifact.\n\n"
        + table(("Variant", "Full: nonzero weights", "Visible: nonzero weights", "Eight-feature: nonzero weights", "Portfolio policies"), model_sizes)
        + "\n\nTies and repeated-position avoidance are part of these computer-executed scorecards. A return followed "
        "immediately by a promotion can revisit a position, so enabling returns does not disable cycle detection. The "
        "same move cap applies. These percentages remain unmeasured as human performance.",
        "### Training, confirmation, and multiple-attempt comparisons {#foundation-return-training}\n\n"
        f"The new variants repeat the original workflow: **{options['train_deals']:,} training deals** "
        f"(seed {seeds['train']}), a coordinate sweep and **{options['mutations']} sparse mutation proposals per family**; "
        f"then **{options['validation_deals']:,} selection deals** (seed {seeds['validation']}) evaluating up to "
        f"{options['finalists']} finalists plus the starting policy. Training contains "
        f"{min(counts):,}–{max(counts):,} candidate evaluations per variant. Full, visible-only, and eight-feature players "
        f"and the policy banks were frozen before **{options['test_deals']:,} confirmation deals** (seed {seeds['test']}). "
        "No confirmation, enlarged primary, or replication result chooses a weight.\n\n"
        "The following table preserves the original confirmation comparison. **Portfolio** means trying several frozen "
        "policies on the same deal and counting success if any wins; it spends multiple attempts and is not the "
        "single-attempt headline player. Visible-only policies exclude hidden identities, while the full player may peek.\n\n"
        + table(("Variant", "Confirmation policy", "Attempts per deal", "Win rate", "95% interval"), comparisons)
        + "\n\nThe confirmation also reapplies the pre-existing **Stage 8 weight vector** and the **starting eight-feature "
        "vector** under the new return-enabled rules. They are baseline policies in the same game, not the saved win "
        "rates from the old no-return sample.\n\n"
        + table(("Variant", "Stage 8 baseline", "95% interval", "Starting eight-feature baseline", "95% interval"), baselines)
        + "\n\nPaired comparisons use the same indexed confirmation deals for each candidate and its named baseline. "
        "The net count is candidate-only wins minus baseline-only wins; the gain divides that count by the fixed "
        "confirmation sample size. Intervals use the recorded **paired normal approximation**, are marginal rather "
        "than simultaneous, and do not isolate a rule change. Portfolio gains additionally spend multiple attempts.\n\n"
        + table(("Variant", "Paired comparison", "Net wins", "Gain (percentage points)", "95% paired interval (points)"), gains)
        + "\n\nAll enlarged results use one model-only attempt and no exact-search fallback. The same "
        f"**{options['max_steps']:,}-move cap** applies to headline and compact players.\n\n"
        + table(("Variant", "Headline cutoffs", "Eight-feature cutoffs", "Primary deals"), cutoffs),
    ]
    summary = []
    for profile, (label, *_rules) in ROLLBACK_PROFILES.items():
        summary.append((label, _percent(first["variants"][profile]["win_probability"], 2),
                        _count(_crossing(milestones, profile, "foundation", 50)),
                        _count(_crossing(milestones, profile, "observed", 50))))
    sections.append(
        "### Progress with foundation returns {#foundation-return-progress}\n\n"
        "For these games, a foundation count can decrease. The foundation progress graphs therefore use each attempt's "
        "**maximum number of cards simultaneously in foundations**, recorded during play, rather than the terminal count "
        "or the number of promotion actions. A return does not erase an earlier reached threshold. The final foundation "
        "count remains the outcome used in the player summaries. The observed-card graph still counts distinct identities "
        "actually exposed, with perfect memory; returning a known card does not add another observation.\n\n"
        "At threshold x the denominator is all attempts that ever reached x, and the numerator is eventual winners among "
        "those attempts. Each attempt counts once. These are empirical fixed-policy continuation rates, not optimal "
        "position values or a causal effect of placing another card in a foundation. The displayed crossings use integer "
        "counts without fitting or interpolation. **Already** means that the measured win fraction is already at least "
        "the target at the starting threshold: zero foundation cards or seven observed cards. **Not reached** means no "
        "measured threshold attained the target. Neither statement is a guarantee for an individual deal. Graph shading "
        "shows pointwise 95% Wilson intervals; the thresholds overlap within attempts.\n\n"
        + table(("Variant", "Win rate at deal", "Maximum foundation cards for ≥50%", "Observed cards for ≥50%"), summary)
    )
    for profile, (label, *_rules) in ROLLBACK_PROFILES.items():
        rows = []
        for target in (50, 75, 90, 95, 99):
            foundation = _crossing(milestones, profile, "foundation", target)
            observed = _crossing(milestones, profile, "observed", target)
            rows.append((f"{target}%", _count(foundation), _rate(foundation), _count(observed), _rate(observed)))
        all_seen = first["variants"][profile]["curves"]["observed"]["rows"][-1]
        sections.append(
            f"#### {label}\n\n"
            f"![{label}: measured eventual wins by maximum foundation count and distinct observed identities.]"
            f"(brute_force/results/{profile}-progress.png)\n\n"
            + table(("Target", "Maximum foundation cards", "Win rate there", "Observed cards", "Win rate there"), rows)
            + f"\n\nOf **{all_seen['deals_reaching']:,} attempts** that observed all 52 identities, "
            f"**{all_seen['wins']:,} eventually won ({_rate(all_seen)})**. "
            f"[Download graph SVG](brute_force/results/{profile}-progress.svg)."
        )
    changes = milestones["summary"]
    sections.append(
        "### Separate checks of the progress milestones {#foundation-return-milestone-check}\n\n"
        f"The 50% crossing agrees in **{changes['fifty_percent_agreements']} of "
        f"{changes['total_fifty_percent_comparisons']} comparisons** between primary and replication. Across all five "
        f"targets and both measures, **{changes['agreements']} of {changes['total_comparisons']} crossings agree**, "
        "including targets not reached in either sample. Pointwise Wilson bands describe conditional proportions, "
        "not uncertainty in the location of an estimated whole-card crossing.\n\n"
        + table(("Variant", "Measure", "Target", "Primary threshold", "Replication threshold"), (
            (ROLLBACK_PROFILES[row["profile"]][0], "Maximum foundation cards" if row["kind"] == "foundation" else "Observed cards",
             f"{row['target_percent']}%", row["primary_threshold"] if row["primary_threshold"] is not None else "Not reached",
             row["replication_threshold"] if row["replication_threshold"] is not None else "Not reached")
            for row in changes["differences"]
        ))
    )
    unlimited = ("draw1_unlimited_rollback", "draw3_unlimited_rollback")
    cycle_rows = []
    cycle_variants = [first["variants"][profile]["cycles"] for profile in unlimited]
    maximum = max(row["max_cycles"] for row in cycle_variants)
    for threshold in sorted({k for k in (1, 2, 3, 4, 5, 10, 20, maximum) if k <= maximum}):
        row = [threshold]
        for variant in cycle_variants:
            point = next((p for p in variant["rows"] if p["threshold"] == threshold), None)
            row.extend((f"{point['deals_reaching']:,}", _rate(point)) if point else ("0", "—"))
        cycle_rows.append(row)
    sections.append(
        "### Stock passes with foundation returns {#foundation-return-cycles}\n\n"
        "The unlimited-return variants also record every actual stock pass begun. The initial pass is 1, and each "
        "selected recycle adds one. Returning a foundation card is not a stock recycle. At pass k the cohort contains "
        "only attempts that reached at least that pass, including both eventual wins and eventual failures. These "
        "percentages can rise or fall as earlier outcomes leave the group; they do not measure the benefit of one more pass.\n\n"
        "![Unlimited games with foundation returns: eventual wins and counts of attempts reaching each stock pass.]"
        "(brute_force/results/rollback-unlimited-cycle-progress.png)\n\n"
        + table(("Pass reached", "Draw one: attempts", "Draw one: win rate", "Draw three: attempts", "Draw three: win rate"), cycle_rows)
        + "\n\n[Download graph SVG](brute_force/results/rollback-unlimited-cycle-progress.svg). "
        "Every observed pass is retained, with pointwise Wilson intervals and qualifying counts. The same fixed "
        "policy, repeated-position rule, and move budget apply throughout."
    )
    sections.append(
        "### Foundation-return evidence and reproduction {#foundation-return-reproduction}\n\n"
        f"The new [protocol](brute_force/results/{prefix}.protocol.json), "
        f"[training and selection](brute_force/results/{prefix}.training.json), "
        f"[frozen policies](brute_force/results/{prefix}.selected-policies.json), and "
        f"[confirmation](brute_force/results/{prefix}.confirmation.json) are kept separately from the original five-game study. "
        "The [enlarged results](brute_force/results/rollback-large-sample-study.json), "
        "[enlarged protocol](brute_force/results/rollback-large-sample.protocol.json), and "
        "[milestones](brute_force/results/rollback-large-sample-milestones.json) retain both samples, all threshold "
        "denominators, policies, and source/outcome hashes. [Descriptive logistic fits](brute_force/results/rollback-progress-logistic.json) "
        "are archived separately; they are not used to select policies or locate the public milestones.\n\n"
        "The [training runner](brute_force/rollback_study.py) repeats the coordinate, validation, and confirmation "
        "workflow. The [enlarged collector](brute_force/rollback_large_sample_study.py) resumes validated indexed "
        "checkpoints with its recorded executable; rebuilding on another platform is not an exact native replay. "
        "The [executed-build manifest](brute_force/results/rollback-executed-build/manifest.json) retains the exact "
        "macOS executable, generated source, and build sidecar, with hashes and pinned-checkpoint recovery instructions. "
        "Use a fresh output prefix or results directory for a new experiment, preserving the published records.\n\n"
        "From `original/`, verify the confirmation and enlarged evidence, then play a selected return-enabled variant:\n\n"
        "```bash\npython3 -m brute_force.verify_variant_study --prefix brute_force/results/rollback-study\n"
        "python3 -m brute_force.rollback_large_sample_study --check\n"
        "python3 -m brute_force.rollback_large_sample_milestones --check\n"
        "python3 -m solitaire.play_variant draw3_unlimited_rollback --policy full --seed 7\n```\n\n"
        "From the repository root, regenerate the new empirical progress and pass-count figures without changing the "
        "original images:\n\n"
        "```bash\npython3 scripts/plot_progress.py --report original/brute_force/results/rollback-large-sample-study.json\n"
        "python3 scripts/plot_cycles.py --report original/brute_force/results/rollback-large-sample-study.json\n"
        "python3 scripts/fit_progress.py --report original/brute_force/results/rollback-large-sample-study.json --check\n```\n\n"
        "Empirical plot checks and the frozen-fit arithmetic check use the standard library. Regenerating figures "
        "requires Matplotlib; refitting descriptive logistic curves additionally requires SciPy. Neither fit family "
        "changes the frozen policy or the directly measured progress milestones. Python playback uses a different "
        "shuffle from the indexed C++ benchmark, so a shared seed alone does not identify the same deal."
    )
    return "\n\n".join(sections)
