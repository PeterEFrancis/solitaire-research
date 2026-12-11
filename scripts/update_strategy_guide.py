#!/usr/bin/env python3
"""Generate the rule-variant report from completed, frozen experiment records.

The page presents the selected single-attempt players and readable explanations.
Generation refuses incomplete or inconsistent inputs. To inspect the small
smoke study without changing the guide:

    python3 scripts/update_strategy_guide.py --prefix variant-smoke --output /tmp/guide-smoke.md
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "original/brute_force/results"
GUIDE = ROOT / "original/strategy-guide.md"
SECTIONS = ROOT / "original/guide-sections"
sys.path.insert(0, str(ROOT / "original"))
from solitaire.player import PARAMETER_NAMES  # noqa: E402
from progress_guide import progress_section  # noqa: E402
from rollback_guide import ROLLBACK_PROFILES, rollback_section  # noqa: E402

START = "<!-- BEGIN GENERATED VARIANT STUDY -->"
END = "<!-- END GENERATED VARIANT STUDY -->"
TITLE = "# Solitaire Research: how rules change strategy"
PROFILES = {
    "draw1_limited": ("Draw one / four passes", 1, 3, True),
    "draw1_unlimited": ("Draw one / unlimited", 1, None, True),
    "draw3_limited": ("Draw three / four passes", 3, 3, True),
    "draw3_unlimited": ("Draw three / unlimited", 3, None, True),
    "vegas": ("Vegas / one pass", 1, 0, False),
}
SIMPLE = {
    "S": "safe_foundation", "R": "reveal_hidden", "B": "tableau_build",
    "D": "stock_action", "W": "waste_to_tableau", "H": "reveal_depth",
    "C": "recycle", "P": "productive_stack_length",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value, label):
    require(type(value) in (int, float) and math.isfinite(value), f"Invalid number: {label}")
    return value


def count(value, label, minimum=0):
    require(type(value) is int and value >= minimum, f"Invalid count: {label}")
    return value


def close(actual, expected, label):
    number(actual, label)
    require(math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10), f"Inconsistent {label}")


def weights(value, label):
    require(isinstance(value, dict) and set(value) == set(PARAMETER_NAMES), f"Invalid parameter map: {label}")
    for key, item in value.items():
        number(item, f"{label}.{key}")
    return value


def wilson(wins, deals):
    z = 1.959963984540054
    p = wins / deals
    denominator = 1 + z * z / deals
    center = (p + z * z / (2 * deals)) / denominator
    half = z * math.sqrt(p * (1 - p) / deals + z * z / (4 * deals * deals)) / denominator
    return center - half, center + half


def check_pair(pair, row, baseline):
    require(isinstance(pair, dict), "Missing paired comparison")
    require(pair["deals"] == row["deals"], "Paired sample size differs")
    b = count(pair["b_candidate_wins_baseline_loses"], "paired b")
    c = count(pair["c_baseline_wins_candidate_loses"], "paired c")
    require(b + c <= row["deals"], "Too many discordant deals")
    require(b - c == pair["net_wins"] == row["wins"] - baseline["wins"], "Paired gain disagrees with wins")
    require(pair["discordant_deals"] == b + c, "Discordant count differs")
    delta = (b - c) / row["deals"]
    se = math.sqrt(max(0.0, (b + c) / row["deals"] - delta * delta) / row["deals"])
    close(pair["delta_percentage_points"], 100 * delta, "paired gain")
    close(pair["standard_error_percentage_points"], 100 * se, "paired standard error")
    interval = pair["paired_normal_95_ci_percentage_points"]
    require(isinstance(interval, list) and len(interval) == 2, "Invalid paired interval")
    z = 1.959963984540054
    for actual, expected in zip(interval, (100 * (delta - z * se), 100 * (delta + z * se))):
        close(actual, expected, "paired interval")


def check_evaluation(row, deals, results_dir):
    require(row["deals"] == deals, "Confirmation sample size differs from protocol")
    wins = count(row["wins"], "wins")
    require(wins <= deals, "Wins exceed deals")
    total = count(row["foundation_cards"], "foundation total")
    squared = count(row["foundation_cards_squared"], "foundation squared total")
    require(52 * wins <= total <= 52 * deals and squared <= 52 * total and total * total <= squared * deals,
            "Invalid foundation totals")
    close(row["win_rate"], wins / deals, "win rate")
    require(isinstance(row["win_rate_wilson_95_ci"], list) and len(row["win_rate_wilson_95_ci"]) == 2, "Invalid Wilson interval")
    for actual, expected in zip(row["win_rate_wilson_95_ci"], wilson(wins, deals)):
        close(actual, expected, "Wilson interval")
    mean = total / deals
    variance = max(0, squared / deals - mean * mean)
    margin = 1.96 * math.sqrt(variance / max(1, deals - 1))
    close(row["mean_foundation_cards"], mean, "mean foundation cards")
    close(row["mean_net_dollars"], 5 * mean - 52, "mean net dollars")
    for key, expected in (
        ("mean_foundation_cards_95_ci", (mean - margin, mean + margin)),
        ("mean_net_dollars_95_ci", (5 * (mean - margin) - 52, 5 * (mean + margin) - 52)),
    ):
        require(len(row[key]) == 2, f"Invalid {key}")
        for actual, target in zip(row[key], expected):
            close(actual, target, key)
    if "cutoffs" in row:
        require(count(row["cutoffs"], "cutoffs") <= deals - wins, "Invalid cutoff count")
        close(row["mean_steps"], count(row["steps"], "steps") / deals, "mean steps")
    for kind in ("wins", "foundations"):
        require((results_dir / row[kind + "_file"]).is_file(), f"Missing retained {kind} outcomes")
        require(re.fullmatch(r"[0-9a-f]{64}", row[kind + "_sha256"]), f"Invalid {kind} digest")


def load_study(prefix, profiles=None):
    profiles = PROFILES if profiles is None else profiles
    records, paths = {}, {}
    for kind in ("protocol", "training", "confirmation", "selected-policies"):
        path = RESULTS / f"{prefix}.{kind}.json"
        paths[kind] = path
        records[kind] = json.loads(path.read_text(encoding="utf-8"))
        require(records[kind].get("schema_version") == 1, f"Unsupported {kind} schema")
        if kind != "protocol":
            require(records[kind].get("complete") is True, f"{kind} is incomplete")
    protocol, training, confirmation, frozen = (records[k] for k in records)
    options = protocol["options"]
    require(set(options["profiles"]) == set(profiles), "Expected every rule variant in this study")
    for key in ("train_deals", "validation_deals", "test_deals", "max_steps", "finalists"):
        count(options[key], key, 1)
    count(options["mutations"], "mutations")
    require(len(set(protocol["seeds"].values())) == 3, "Experiment splits must use distinct seeds")
    require(confirmation["protocol"] == paths["protocol"].name, "Wrong confirmation protocol")
    require(confirmation["frozen_policies_sha256"] == hashlib.sha256(paths["selected-policies"].read_bytes()).hexdigest(),
            "Frozen policies changed after confirmation")
    if prefix == "variant-study":
        expected = {"train_deals": 5000, "validation_deals": 50000, "test_deals": 250000,
                    "max_steps": 1000, "mutations": 24, "finalists": 4}
        require(all(options[key] == value for key, value in expected.items()), "Final study does not match its planned settings")
        require(protocol["seeds"]["test"] == 2026092699, "Wrong final confirmation seed")
    visible = set(json.loads((RESULTS / "human-strategy-candidates.json").read_text())["audit"]["current_visible_features"])
    for record in (training, confirmation, frozen):
        require(set(record["variants"]) == set(profiles), "Missing variant records")
    for profile, (_, draw, recycles, split) in profiles.items():
        expected = dict(n=13, k=2, t=7, draw_count=draw, max_recycles=recycles,
                        allow_tableau_stack_splitting=split)
        if profile.endswith("_rollback"):
            expected["allow_foundation_to_tableau"] = True
        train, result, selected = (record["variants"][profile] for record in (training, confirmation, frozen))
        for record in (train, result, selected):
            require(record["config"] == expected, f"Wrong rules for {profile}")
        require(train["training_evaluations"] == len(train["history"]) > 0, "Invalid training history")
        require(all(row["deals"] == options["train_deals"] for row in train["history"]), "Wrong training sample size")
        families = {"full", "visible", "simple_eight"} | ({"profit"} if profile == "vegas" else set())
        require(set(selected["policies"]) == families == set(train["validation"]), "Missing policy families")
        for family in families:
            policy = weights(selected["policies"][family], f"{profile}.{family}")
            validation = train["validation"][family]
            require(validation and all(row["deals"] == options["validation_deals"] for row in validation), "Wrong validation sample size")
            require(policy == validation[0]["parameters"], "Selected policy differs from validation winner")
            if family in ("visible", "simple_eight"):
                allowed = visible if family == "visible" else set(SIMPLE.values())
                require(all(not value or name in allowed for name, value in policy.items()), f"Information restriction violated: {family}")
        require(selected["parameters"] == selected["policies"]["full"], "Full policy copies disagree")
        require(1 <= len(selected["portfolio"]) <= 6, "Invalid portfolio size")
        for policy in selected["portfolio"]:
            weights(policy, f"{profile}.portfolio")
        require(selected["policies"]["full"] in selected["portfolio"], "Portfolio omits selected full policy")
        evaluations = result["evaluations"]
        members = [f"portfolio_{index}" for index in range(len(selected["portfolio"]))]
        require(set(evaluations) == families | {"stage8_baseline", "simple_eight_baseline", "portfolio"} | set(members), "Unexpected confirmation policies")
        for row in evaluations.values():
            check_evaluation(row, options["test_deals"], RESULTS)
            check_pair(row["paired_vs_stage8"], row, evaluations["stage8_baseline"])
        bank = evaluations["portfolio"]
        require(bank["members"] == members and bank["attempts_per_deal"] == len(members), "Portfolio membership differs")
        require(bank["wins"] >= evaluations["full"]["wins"], "Portfolio lost a selected-full win")
        check_pair(bank["paired_vs_selected_full"], bank, evaluations["full"])
        check_pair(evaluations["simple_eight"]["paired_vs_simple_baseline"], evaluations["simple_eight"], evaluations["simple_eight_baseline"])
    return records


def pct(value, digits=4):
    return f"{100 * value:.{digits}f}%"


def ci(values, percent=False, digits=3):
    values = [value * (100 if percent else 1) for value in values]
    return f"{values[0]:.{digits}f} to {values[1]:.{digits}f}" + ("%" if percent else "")


def signed(value, digits=4):
    return f"{value:+.{digits}f}".replace("-", "−")


def money(value):
    return ("−" if value < 0 else "+") + f"${abs(value):.2f}"


def active(policy):
    return sum(value != 0 for value in policy.values())


def coefficient(value):
    return f"{value:.17g}".replace("-", "−")


def move_expression(constant=0, length=0, depth=0):
    """Render a numeric affine score, retaining future nonzero L/h terms."""
    parts = []
    for value, variable in ((constant, ""), (length, "L"), (depth, "h")):
        if value == 0:
            continue
        magnitude = "" if variable and abs(value) == 1 else coefficient(abs(value))
        term = magnitude + variable
        parts.append(("−" if value < 0 else "") + term if not parts
                     else (" − " if value < 0 else " + ") + term)
    return "".join(parts) or "0"


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "|".join(":--" for _ in headers) + "|"]
                     + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def explanation(name, values=None):
    """Editorial Markdown uses links relative to the assembled canonical guide."""
    text = (SECTIONS / name).read_text(encoding="utf-8").strip()
    for key, value in (values or {}).items():
        text = text.replace("{{" + key + "}}", str(value))
    require(not re.search(r"\{\{[a-z_0-9]+\}\}", text), f"Unresolved evidence value in {name}")
    return text


def riffle_results_section():
    """Render the completed fresh-deck and cyclic-cut solvability studies."""
    from plot_riffle_study import validated_report

    directory = RESULTS / "riffle-study"
    report, rows, digest = validated_report(directory / "summary.json")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["files"]["summary.json"]["sha256"] == digest, "Riffle summary differs from its frozen manifest")
    for image in ("solvability-vs-riffles.png", "solvability-vs-riffles.svg"):
        require(hashlib.sha256((directory / image).read_bytes()).hexdigest()
                == manifest["files"][image]["sha256"], "Riffle graph differs from its verified source")
    require(all(row["unknown"] == 0 for row in rows), "Riffle study contains unresolved deals")
    require(all(row["count"] == (1 if row["n"] == 0 else 10_000) for row in rows),
            "Riffle study sample sizes differ from the fixed protocol")
    expected_deck = list(range(26)) + list(range(51, 38, -1)) + list(range(38, 25, -1))
    require(report["protocol"]["top_to_bottom_new_deck"] == expected_deck,
            "Riffle study new-deck order differs")
    verification = json.loads((directory / "verification.json").read_text(encoding="utf-8"))
    counts = {"win": sum(row["wins"] for row in rows), "loss": sum(row["losses"] for row in rows)}
    require(verification["status"] == "passed" and verification["counts"] == counts
            and verification["unique_fixed_sample_ids"] == 100_001
            and verification["all_latest_wins_replayed_without_rollback"]
            and verification["all_latest_losses_checked_against_approved_rules_and_sources"],
            "Riffle study verification differs from its outcome counts")
    rotations = json.loads((directory / "cyclic-rotations/summary.json").read_text(encoding="utf-8"))
    cuts = sorted(rotations["rows"], key=lambda row: row["offset"])
    require([row["offset"] for row in cuts] == list(range(52)), "Cyclic cuts omit or duplicate rotations")
    require(rotations["rules"] == report["protocol"]["rules"] and rotations["starting_deck"] == expected_deck,
            "Cyclic cuts use a different deck or game")
    require(all(row["verdict"] in ("win", "loss") for row in cuts), "Cyclic cuts contain unresolved deals")
    ranks = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
    for row in cuts:
        card = expected_deck[row["offset"]]
        require(row["top_card"] == ranks[card % 13] + "♣♦♠♥"[card // 13], "Cyclic-cut top card differs")
    losing = [row for row in cuts if row["verdict"] == "loss"]
    cut_wins = len(cuts) - len(losing)
    require(rotations["counts"] == {"win": cut_wins, "loss": len(losing), "unknown": 0}
            and rotations["verification"]["all_52_rotations_reconstructed"]
            and rotations["verification"]["unresolved"] == 0,
            "Cyclic-cut verification differs from its outcomes")
    values = {
        "riffle_decks": f"{sum(row['count'] for row in rows):,}",
        "riffle_rates": table(
            ("Riffles", "Deals", "Winnable deals", "Solvability", "±1 SD (percentage points)"),
            [(row["n"], f"{row['count']:,}", f"{row['wins']:,}", f"{100 * row['value']:.2f}%",
              "0 (exact)" if row["exact"] else f"{100 * row['sigma']:.3f}") for row in rows]),
        "cyclic_wins": cut_wins,
        "cyclic_losses": len(losing),
        "cyclic_losing_cuts": table(("Top cards moved to the bottom", "New top card"),
                                    [(row["offset"], row["top_card"]) for row in losing]),
    }
    return explanation("riffle-shuffles.md", values)


def vegas_earnings_section(earnings, frozen, large=None):
    policies = earnings["policies"]
    main = policies["profit"]
    events = main["events"]
    quantiles = main["quantiles_net_dollars"]
    groups = []
    for group in main["bins"]:
        low, high = group["foundation_cards_min"], group["foundation_cards_max"]
        cards = str(low) if low == high else f"{low}–{high}"
        net = money(5 * low - 52)
        if low != high:
            net += " to " + money(5 * high - 52)
        groups.append((cards, net, f"{group['count']:,}", pct(group["probability"])))
    return "## Vegas: what do you earn per $52 deal? {#vegas-earnings}\n\n" + (
        "The advisor-inspired Vegas game uses draw one, one pass, and whole visible-run transfers. Pay **$52 for the deck and receive "
        "$5 per foundation card**: net earnings are **5 × foundation cards − 52**. Turning a card face up earns nothing. These are the "
        "rules of this experiment, not a claim about every casino.\n\n"
        f"The main earnings policy is the **payout-focused policy**, selected to maximize foundation cards, with "
        f"{active(frozen['vegas']['policies']['profit'])} nonzero weights. On {main['sample_size']:,} fresh primary deals, its "
        f"**mean net return was {money(main['mean_net_dollars'])} per deal; the median was {money(main['median_net_dollars'])}.** "
        f"It made a profit on {pct(events['profit']['probability'])} of deals and a loss on {pct(events['loss']['probability'])}. "
        f"It lost the entire $52 stake on {pct(events['full_loss']['probability'])} and completed all 52 foundation cards on "
        f"{pct(events['full_win']['probability'])}. This fixed policy can inspect the full deal; these are computer results, not measured "
        "human earnings.\n\n"
        "**Exactly breaking even is impossible:** ten foundation cards return $50, a $2 loss; eleven return $55, a $3 profit. "
        "Possible net returns run from −$52 to +$208 in $5 steps.\n\n"
        "The 5th, 25th, 50th, 75th, and 95th percentiles of individual net returns were "
        + ", ".join(money(quantiles[key]) for key in ("q05", "q25", "q50", "q75", "q95")) + ", respectively. "
        "The mean's 95% confidence interval is "
        + " to ".join(money(value) for value in main["mean_net_dollars_95_ci"])
        + ". This normal-approximation interval describes uncertainty in the **average**, not a range containing 95% of individual "
        "deal outcomes. The return distribution is uneven: frequent losses coexist with a smaller chance of much larger positive payouts."
    ) + "\n\n" + (
        "![Distribution of net earnings from the payout-focused Vegas policy: losses are common, with a smaller positive-return tail "
        "extending to a $208 net win.](brute_force/results/vegas-earnings.png)\n\n"
        f"*Net earnings for the payout-focused policy on {main['sample_size']:,} primary deals.*"
    ) + "\n\n" + table(("Foundation cards", "Net earnings", "Deals", "Probability"), groups) + "\n\n" + (
        "**These results do not isolate the value of splitting stacks.** The Vegas rules change both the stock-pass limit and permission "
        "to split face-up runs. Comparing Vegas with a four-pass game cannot tell us how much of the difference comes from splitting alone. "
        "That requires a matched one-pass comparison with splitting allowed and forbidden; this study has not performed it.\n\n"
        + (f"On the separate {large['replication']['variants']['vegas']['sample_size']:,}-deal check, the same policy's mean net return was "
           f"{money(large['replication']['variants']['vegas']['earnings']['mean_net_dollars'])}, with a 95% interval of "
           + " to ".join(money(value) for value in large['replication']['variants']['vegas']['earnings']['mean_net_dollars_95_ci'])
           + ". These attempts are not pooled into the primary distribution.\n\n" if large is not None else "")
        + "The [complete study results](brute_force/results/large-sample-study.json) include the 53-point earnings distribution, "
        "quantiles, event probabilities, and provenance for both samples. Its Vegas headline record uses the frozen `profit` policy. "
        "The [study analyzer](brute_force/large_sample_study.py) reconstructs these statistics from the retained outcomes, using the "
        "[payout analyzer](brute_force/vegas_earnings.py). Verify the results with:\n\n"
        "```bash\ncd original\npython3 -m brute_force.large_sample_study --check\n```\n\n"
        "To regenerate the chart with the [plotting script](../scripts/plot_vegas_earnings.py), "
        "run `python3 scripts/plot_vegas_earnings.py --report original/brute_force/results/large-sample-study.json --split primary` "
        "from the repository root "
        "with the optional Matplotlib dependency installed."
    )


def enlarged_evaluation(row):
    """Map a verified enlarged-sample record to the guide's display fields."""
    return {
        "deals": row["sample_size"], "wins": row["wins"],
        "win_rate": row["win_probability"], "win_rate_wilson_95_ci": row["win_wilson_95_ci"],
        "cutoffs": row["cutoffs"], "steps": row["total_steps"],
        "mean_foundation_cards": row["mean_foundations"],
        "mean_net_dollars": row["earnings"]["mean_net_dollars"],
        "mean_net_dollars_95_ci": row["earnings"]["mean_net_dollars_95_ci"],
    }


def expanded_report(records, prefix, earnings=None, large=None):
    protocol = records["protocol"]
    options, seeds = protocol["options"], protocol["seeds"]
    frozen = records["selected-policies"]["variants"]
    variants = records["confirmation"]["variants"]
    original_deals = options["test_deals"]
    deals = original_deals
    headline = {profile: "profit" if profile == "vegas" else "full" for profile in PROFILES}
    if large is not None:
        primary = large["primary"]["variants"]
        replication = large["replication"]["variants"]
        require(set(primary) == set(replication) == set(PROFILES), "Enlarged evaluation omits variants")
        deals = primary["vegas"]["sample_size"]
        replication_deals = replication["vegas"]["sample_size"]
        for split, size in ((primary, deals), (replication, replication_deals)):
            require(all(row["sample_size"] == row["scorecard"]["sample_size"] == size for row in split.values()),
                    "Current players must share their split's sample size")
        variants = {profile: {"evaluations": {
            headline[profile]: enlarged_evaluation(primary[profile]),
            "simple_eight": enlarged_evaluation(primary[profile]["scorecard"]),
        }} for profile in PROFILES}
        earnings = {"policies": {"profit": primary["vegas"]["earnings"]}}
    values = {
        "primary_deals": f"{deals:,}",
        "replication_deals": f"{replication_deals:,}" if large is not None else "—",
        "draw1_unlimited_win_rate": pct(variants["draw1_unlimited"]["evaluations"]["full"]["win_rate"], 2),
        "draw3_unlimited_win_rate": pct(variants["draw3_unlimited"]["evaluations"]["full"]["win_rate"], 2),
    }
    any_cutoffs = any(
        variants[profile]["evaluations"][family]["cutoffs"] > 0
        for profile in PROFILES
        for family in ((headline[profile], "simple_eight") if large is not None else (headline[profile],))
    )
    cutoff_summary = (
        f"**Some primary-sample runs in the original five games reached the {options['max_steps']:,}-move limit without winning.**"
        if any_cutoffs else
        f"**No primary-sample run in the original five games was stopped by the {options['max_steps']:,}-move limit.**"
    )
    rule_rows, result_rows, cutoff_rows, coefficient_rows, scorecard_results = [], [], [], [], []
    for profile, (label, draw, recycles, split) in PROFILES.items():
        selected, evaluations = frozen[profile], variants[profile]["evaluations"]
        rule_rows.append((label, draw, "Unlimited" if recycles is None else recycles + 1,
                          "Allowed" if split else "Whole visible run only"))
        family = headline[profile]
        row = evaluations[family]
        result = [label, "Earnings / foundation cards" if profile == "vegas" else "Complete wins",
                  f"{row['wins']:,}", pct(row["win_rate"]),
                  ci(row["win_rate_wilson_95_ci"], percent=True), active(selected["policies"][family])]
        if large is not None:
            result.append(pct(replication[profile]["win_probability"]))
        result_rows.append(result)
        compact = evaluations["simple_eight"]
        cutoff_rows.append((label, f"{row['cutoffs']:,}")
                           + ((f"{compact['cutoffs']:,}",) if large is not None else ())
                           + (f"{deals:,}",))
        scorecard_result = [label, pct(compact["win_rate"]), ci(compact["win_rate_wilson_95_ci"], percent=True)]
        if large is not None:
            scorecard_result.append(pct(replication[profile]["scorecard"]["win_probability"]))
        scorecard_results.append(scorecard_result)
        simple = selected["policies"]["simple_eight"]
        coefficient_rows.append((label, *(coefficient(simple[name]) for name in SIMPLE.values())))
    vegas = variants["vegas"]["evaluations"]
    payout = vegas["profit"]
    vegas_rows = [("Selected payout player", pct(payout["win_rate"]), f"{payout['mean_foundation_cards']:.4f}",
                   money(payout["mean_net_dollars"]), " to ".join(money(value) for value in payout["mean_net_dollars_95_ci"]))]
    training_counts = [records["training"]["variants"][profile]["training_evaluations"] for profile in PROFILES]
    simple_policies = [frozen[profile]["policies"]["simple_eight"] for profile in PROFILES]
    simplify = all(policy["tableau_build"] == -1 and policy["productive_stack_length"] == 1
                   and policy["reveal_depth"] == 1 for policy in simple_policies)
    score_note = " Their common B=−1, P=1, H=1 simplify the scores below." if simplify else ""
    score_columns = []
    for profile, policy in zip(PROFILES, simple_policies):
        s, r, b, d, w, h, c, p = (policy[name] for name in SIMPLE.values())
        score_columns.append((
            coefficient(d), "Unavailable" if PROFILES[profile][2] == 0 else coefficient(d + c),
            coefficient(b + w), coefficient(s), move_expression(r, b + p, h),
            move_expression(length=b + p), move_expression(length=b), move_expression(r, depth=h),
        ))
    score_rows = [(label, *(column[index] for column in score_columns)) for index, label in enumerate((
        "Draw", "Recycle", "Waste to tableau", "Foundation passing support test, no reveal",
        "Tableau transfer revealing a card", "Transfer emptying source, no reveal", "Other tableau transfer",
        "Bonus when a foundation move reveals a card",
    ))]
    vegas_simple = frozen["vegas"]["policies"]["simple_eight"]
    vegas_reveal = vegas_simple["reveal_hidden"] + 4 * vegas_simple["reveal_depth"]
    vegas_foundation = vegas_simple["safe_foundation"]
    examples = (
        "For example, in Vegas a revealing transfer with four face-down cards in its source scores "
        f"{coefficient(vegas_reveal)}" + (" (independent of run length)" if simplify else " before any length term") + ", "
        + ("beating" if vegas_reveal > vegas_foundation and simplify else "compared with")
        + f" a nonrevealing foundation move passing the support test at {coefficient(vegas_foundation)}; "
        f"drawing scores {coefficient(vegas_simple['stock_action'])}. "
        "In unlimited draw-one, recycling scores "
        f"{coefficient(simple_policies[1]['stock_action'] + simple_policies[1]['recycle'])}. "
        "A foundation move failing the support test starts at 0 and still receives any reveal bonus."
    )
    draw_one = simple_policies[1]
    transfer_score = (3 * draw_one["tableau_build"] + draw_one["reveal_hidden"]
                      + 4 * draw_one["reveal_depth"] + 3 * draw_one["productive_stack_length"])
    worked_example = (
        "### Worked example: adding the contributions\n\n"
        "In draw-one/unlimited, suppose a legal three-card tableau transfer uncovers a card in a source with four hidden cards. "
        "The four contributing scorecard features have values B=3, R=1, H=4, and P=3. Multiplying by that row's weights gives:\n\n"
        f"> **3 × ({coefficient(draw_one['tableau_build'])}) + {coefficient(draw_one['reveal_hidden'])} "
        f"+ 4 × {coefficient(draw_one['reveal_depth'])} + 3 × {coefficient(draw_one['productive_stack_length'])} "
        f"= {coefficient(transfer_score)}.**\n\n"
        f"A foundation move passing the support test without revealing a card scores {coefficient(draw_one['safe_foundation'])}; "
        f"drawing scores {coefficient(draw_one['stock_action'])}. The player compares the totals for all eligible moves. "
        "If the foundation move also reveals a card, it receives the reveal and depth contributions too."
    )
    warning = ("> **Smoke-test preview.** These tiny samples test the reporting pipeline and are not research findings.\n\n"
               if deals < 1000 else "")
    sections = [
        warning + (
            f"How well can a simple computer scorecard play Klondike, and what can a person learn from it? This guide presents our "
            f"**best selected single-attempt player for each rule set**, tested on **{deals:,} fresh primary deals per version**. "
            "The computer can inspect hidden cards. A separate eight-feature scorecard uses visible information and gives practical "
            "playing priorities. These policy tests establish neither optimal play nor human performance.\n\n"
            "Start with [how the player works](#how-the-player-works), inspect the [results](#what-the-independent-test-found), "
            "or look up a measurement in the [42-feature reference](#feature-catalog)."
        ),
        "## The five games\n\n" + table(("Variant", "Cards per draw", "Maximum stock passes", "Splitting face-up stacks"), rule_rows) + "\n\n" + (
            "All versions use 52 cards, seven tableau columns, alternating descending building, kings in empty columns, and ascending suit "
            "foundations with no return moves. Four passes includes three recycles. Draw three turns up at most three remaining cards; only "
            "the waste's top card is playable. Vegas transfers move the entire visible run; individual top cards may still go to foundations.\n\n"
            "The **tableau** is the seven working columns. The **stock** is the reserve you draw from; drawn cards accumulate in the "
            "**waste**, whose top card can be played. The four **foundations** build upward by suit from ace to king. "
            "**Splitting a stack** means moving only the end of a face-up run, leaving some face-up cards in its source.\n\n"
            f"**Unlimited is a rule, not an unlimited computation.** Each greedy policy trajectory has a {options['max_steps']:,}-move cap "
            "and repeated-position avoidance. A cutoff is a policy failure within that budget, not a proof that the deal is unsolvable."
        ),
        explanation("players-and-training.md", values) if prefix == "variant-study" else
        "## How the player works {#how-the-player-works}\n\nEach selected player chooses the highest weighted move score and makes one attempt per deal.",
        "## Original five games: results on held-out deals {#what-the-independent-test-found}\n\n" + (
            "Each row below covers an original no-return variant and reports **one selected computer player, one attempt per deal**. “Best” means selected on validation deals among "
            "the candidates searched; it is not a claim of optimality. Each player can inspect the complete deal through its features. "
            "The first four players were selected for complete wins. Vegas uses the payout-focused player selected for foundation cards "
            "and earnings, so its full-win rate is a secondary result.\n\n"
            f"**Complete wins** counts games with all 52 cards in the foundations, out of {deals:,}. **Win rate** is that count divided "
            "by the number of deals. **Nonzero weights** counts the features with a nonzero coefficient, out of 42 available. "
            "A coefficient can be nonzero even if its feature never applies under that rule.\n\n"
        ) + table(("Variant", "Selection objective", "Complete wins", "Win rate", "95% interval", "Nonzero weights")
                  + (("Separate check",) if large is not None else ()), result_rows) + "\n\n" + (
            (f"Counts and confidence intervals use the {deals:,}-deal primary sample. **Separate check** gives the win rate on "
             f"{replication_deals:,} additional deals per variant, using the same frozen players; these samples are not pooled.\n\n"
             if large is not None else "") +
            "The 95% Wilson intervals describe sampling uncertainty for each frozen player's win rate. They assume IID-uniform sampling "
            "as an interpretation of seeded shuffles, are marginal rather than simultaneous, and do not cover uncertainty about model "
            "design or implementation. A failed attempt does not prove that the deal is unsolvable.\n\n"
            "The test deals were held out from training and model selection; “independent” does not mean an external replication. "
            "Cross-rule comparisons also change selected weights, so they do not isolate the effect of a single rule. "
            "The [published winnability estimates](#published-results) put these policy win rates in context. "
            "The [earlier-research comparison](#earlier-research) explains why other published win rates need matching rules and methods."
        ),
        "## Scorecards for the original five games {#a-scorecard-for-each-rule}\n\n" + (
            "For a playable strategy, use this simpler **eight-feature scorecard**, separately tuned for each rule set. It uses currently "
            "visible cards and counts, with no hidden identities or buried-waste memory. These are compact alternatives to the full-information "
            "computer player above, and their measured rates are reported separately below. The eight features were chosen for observability "
            "and simplicity, informed by fitted weights and feature-removal experiments; they are not a proven best subset.\n\n"
            "Score each eligible legal move and take the highest score. These are the frozen eight-feature weights. **L** is a transferred "
            "stack's length and **h** is the source column's face-down-card count before a revealing move. The feature called **safe foundation** "
            "tests only promotions from the waste or tableau to a foundation: an ace passes, as does a card whose opposite-color "
            "foundations have both reached at least one rank below it. Foundation returns give zero. "
            "This tests tableau support; it does not prove that immediately removing a waste card is best under draw-three packet timing. "
            "The benchmark does not force these moves, and failing the test does not make a foundation move illegal."
        ) + "\n\n" + table(("Term", "Meaning and feature value"), (
            ("[S: Foundation support](#feature-safe-foundation)", "1 for a move to a foundation passing the support test above; 0 for foundation returns and other moves."),
            ("[R: Reveal](#feature-reveal-hidden)", "1 if the move uncovers a face-down tableau card."),
            ("[B: Tableau cards](#feature-tableau-build)", "Number of cards placed onto the tableau: 1 from waste or an allowed foundation return, or L in a tableau transfer."),
            ("[D: Stock action](#feature-stock-action)", "1 for drawing or recycling; a draw-three action still counts as 1."),
            ("[W: Waste play](#feature-waste-to-tableau)", "1 when the waste top moves onto the tableau."),
            ("[H: Reveal depth](#feature-reveal-depth)", "h hidden cards in the source before a revealing move; 0 if nothing is revealed."),
            ("[C: Recycle](#feature-recycle)", "1 for a recycle, in addition to D. Drawing alone gives 0 here."),
            ("[P: Productive transfer](#feature-productive-stack-length)", "L for a tableau transfer revealing a card or emptying its source; otherwise 0."),
        )) + "\n\n" + table(("Variant", "S", "R", "B", "D", "W", "H", "C", "P"), coefficient_rows) + "\n\n" + (
            "Coefficients: foundation-support test **S**, reveal **R**, tableau cards **B**, stock action **D**, waste-to-tableau **W**, "
            "reveal depth **H**, recycle **C**, productive transfer **P**."
        ) + score_note + "\n\n" + table(("Move", "Draw 1 / four", "Draw 1 / unlimited", "Draw 3 / four", "Draw 3 / unlimited", "Vegas"), score_rows)
        + "\n\n" + worked_example + "\n\n" + examples + "\n\n" + (
            "Vegas has no recycle or partial-run transfer. Revealing and emptying are mutually exclusive. The program excludes repeated "
            "positions and redundant whole-column relocations to empty columns. Ties favor stock actions, then waste moves, then tableau "
            "sources left to right; foundations precede transfers, generated longest first. Equivalent empty destinations use the first column."
        ) + "\n\n### Measured performance of the playable scorecards\n\n" + (
            f"These are **computer-executed scorecards** on the same {deals:,} held-out deals per variant. Exact bookkeeping, "
            "cycle avoidance, and tie-breaking are part of the experiment. A person may use the priorities, but these percentages "
            "are not established human win rates. The Vegas scorecard was selected for wins; its earnings have not been separately optimized.\n\n"
        ) + table(("Variant", "Eight-feature win rate", "95% interval")
                  + (("Separate check",) if large is not None else ()), scorecard_results),
        "## Turning the scores into play\n\n" + (
            "Uncover blocked columns, use the foundation-support test, and distinguish productive transfers from rearrangement. The coefficients "
            "express competing priorities, not unconditional instructions. A reserve card may still be needed as an intermediate tableau support.\n\n"
            "Unlimited draw-one allows returning later, changing waste urgency compared with a last pass, without guaranteeing progress. Under "
            "draw three, removing cards changes later packet alignment. Inspect the exposed waste card; one-card stock habits need rethinking.\n\n"
            "Some buried draw-three packet cards were never exposed on top. Their identities are not automatically valid memory features. "
            "The eight-feature scorecards therefore omit all three waste-history features in every variant. The headline computer players "
            "can inspect hidden identities through successor scoring; their rates are not established human-performance rates."
        ),
        explanation("published-results.md", values) if prefix == "variant-study" else
        "## Published winnability results {#published-results}\n\nPolicy win rates and full-information solvability are different quantities.",
        riffle_results_section() if prefix == "variant-study" else "",
        explanation("earlier-research.md") if prefix == "variant-study" else
        "## Earlier research {#earlier-research}\n\nComparisons require matching rules, information, action representation, and stopping conditions.",
        vegas_earnings_section(earnings, frozen, large) if earnings is not None else "## The Vegas objective: cards returned, not only complete wins\n\n" + (
            "This advisor-inspired experiment pays **$5 per foundation card, minus $52 for the deck**. Turning a card face up earns nothing. "
            "These explicitly defined rules are not a claim about all casinos. Optimizing complete wins can select a different policy from "
            "optimizing foundation cards."
        ) + "\n\n" + table(("Policy", "Win rate", "Mean foundation cards", "Mean net return", "95% interval for mean return"), vegas_rows) + "\n\n" + (
            f"The separately selected foundation-focused policy has {active(frozen['vegas']['policies']['profit'])} nonzero weights and was optimized "
            "for foundation count, breaking ties by wins and moves. Return intervals use a normal approximation and the recorded foundation "
            "totals and squared totals. They describe the fixed policy and shuffle model, without guaranteeing profit."
        ),
        progress_section(RESULTS, PROFILES, table, large=large) if prefix == "variant-study" else
        "## Progress and winning {#progress-and-winning}\n\nProgress curves use the frozen full confirmation sample.",
        "## Original five games: training, evaluation, and computation limits {#search-confirmation-and-computation-limits}\n\n" + (
            f"For the original five games, training used {options['train_deals']:,} common deals (seed {seeds['train']}), rule-sensitive starting points, a coordinate sweep, "
            f"and {options['mutations']} sparse mutation proposals per family. The training record contains {min(training_counts):,}–{max(training_counts):,} "
            f"distinct candidate evaluations per variant across its families. Up to {options['finalists']} leading candidates plus the family's "
            f"starting policy were evaluated on {options['validation_deals']:,} different deals (seed {seeds['validation']}). Validation selected "
            "the single policies. Complete wins were primary, except for the Vegas foundation objective.\n\n"
            "This search was not exhaustive. Unlimited-pass models have consumed-pass-pressure coefficients fixed to zero.\n\n"
            + (f"Evaluation of these original five games uses {deals:,} primary deals and {replication_deals:,} separate replication deals per variant. "
               "Both the headline player and eight-feature scorecard use the same indexed deals within each sample. "
               "Weights and features are fixed before evaluation; neither sample is used for selection, and both are separate "
               "from training and validation. The [evaluation protocol](brute_force/results/large-sample.protocol.json) records "
               "the seeds, indexed deal ranges, source hashes, policies, and move limit.\n\n"
               if large is not None else
               f"Evaluation uses {deals:,} held-out deals (seed {seeds['test']}) with fixed policies. "
               "These deals are not used to choose weights or features.\n\n") +
            "### Runs stopped by the move limit\n\n"
        ) + cutoff_summary + " " + (
            "The table counts runs that reached this limit without winning. A zero means no run was cut short by the move budget; "
            "it is not a win count, loss count, or count of unsolvable deals. A run can also stop when no eligible continuation remains "
            "after move pruning and repeated-position avoidance. That is a failure of this policy's trajectory, not a proof that the "
            "deal cannot be won. Increasing the move limit alone cannot extend a trajectory that has already stopped this way.\n\n"
            "The table follows the headline players, including the payout-focused Vegas player. "
            + ("The separate eight-feature column reports the scorecards on the same primary deals." if large is not None else "")
        ) + "\n\n" + table(("Variant", "Headline attempts stopped")
                            + (("Eight-feature attempts stopped",) if large is not None else ())
                            + ("Primary deals",), cutoff_rows),
        explanation("features.md"),
        "## Evidence and reproduction\n\n" + (
            ("The [study results](brute_force/results/large-sample-study.json) and "
             "[evaluation protocol](brute_force/results/large-sample.protocol.json) document both samples, "
             "including the original ten frozen players. From `original/`, use `python3 -m brute_force.large_sample_study --check` "
             "to reconstruct and verify the statistics from retained outcomes.\n\n" if large is not None else "") +
            f"The [training protocol](brute_force/results/{prefix}.protocol.json), "
            f"[training and validation record](brute_force/results/{prefix}.training.json), and "
            f"[selected weights](brute_force/results/{prefix}.selected-policies.json) document how the players are chosen. "
            "Indexed outcomes, source hashes, and executable hashes document provenance. Different C++ standard-library shuffles can produce "
            "different deals; exact replay requires matching the build.\n\n"
            "Build the native player from the repository root, then run a selected policy in Python:\n\n"
            "```bash\npython3 scripts/build_native.py\ncd original\n"
            "python3 -m solitaire.play_variant draw3_unlimited --policy full --seed 7\n```\n\n"
            "Python's seeded deal is not an indexed native replay. Use `--policy simple_eight` for the playable scorecard, "
            "or `vegas --policy profit` for the selected Vegas earnings player. Other variants are "
            "`draw1_limited`, `draw1_unlimited`, and `draw3_limited`. "
            "The [study runner](brute_force/variant_study.py) supplies the experimental protocol; "
            "[this report generator](../scripts/update_strategy_guide.py) derives tables from completed records and assembles the "
            "[explanatory sections](guide-sections/players-and-training.md)."
        ),
    ]
    return "\n\n".join(sections)


def document(report):
    return TITLE + "\n\n" + START + "\n\n" + report + "\n\n" + END + "\n"


def include_foundation_returns(report, records, large, milestones, prefix):
    """Add the four complete new studies without rewriting the old outcomes."""
    addition = rollback_section(records, large, milestones, table, SIMPLE, prefix=prefix)
    marker = "\n\n## Published winnability results"
    require(marker in report, "Missing insertion point for the foundation-return extension")
    report = report.replace(marker, "\n\n" + addition + marker, 1)
    report = report.replace("## The five games", "## The original five games", 1)
    report = report.replace("All versions use 52 cards", "The original five versions use 52 cards", 1)
    introduction = ("Four additional versions allow returning foundation cards to the tableau; their independently trained "
                    "players, scorecards, and full analyses appear in [foundation returns](#foundation-returns). "
                    "Together these make nine rule variants.\n\n")
    return introduction + report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", default="variant-study", help="Result filename prefix")
    parser.add_argument("--output", type=Path, default=GUIDE, help="Destination; defaults to the canonical guide")
    parser.add_argument("--check", action="store_true", help="Check the destination matches current evidence without writing it")
    parser.add_argument("--rollback-prefix", help="Add the complete four-variant foundation-return study (auto-detected for the canonical guide)")
    parser.add_argument("--rollback-large-report", type=Path,
                        default=RESULTS / "rollback-large-sample-study.json")
    args = parser.parse_args()
    if Path(args.prefix).name != args.prefix:
        parser.error("--prefix must be a filename prefix")
    if args.rollback_prefix is not None and Path(args.rollback_prefix).name != args.rollback_prefix:
        parser.error("--rollback-prefix must be a filename prefix")
    if args.prefix != "variant-study" and args.output.resolve() == GUIDE.resolve():
        parser.error("Use --output for a smoke/custom study; it must not overwrite the canonical guide")
    try:
        records = load_study(args.prefix)
        earnings = large = None
        if args.prefix == "variant-study":
            from brute_force.large_sample_study import build_report
            large = json.loads((RESULTS / "large-sample-study.json").read_text(encoding="utf-8"))
            require(large == build_report(results_dir=RESULTS), "Enlarged study is stale or inconsistent with retained outcomes")
        report = expanded_report(records, args.prefix, earnings, large)
        rollback_prefix = args.rollback_prefix
        if (rollback_prefix is None and args.prefix == "variant-study"
                and (RESULTS / "rollback-study.protocol.json").is_file()):
            rollback_prefix = "rollback-study"
        if rollback_prefix is not None:
            from brute_force.rollback_large_sample_study import build_report as reconstruct_returns
            from brute_force.rollback_large_sample_milestones import build_report as reconstruct_milestones
            new_records = load_study(rollback_prefix, profiles=ROLLBACK_PROFILES)
            new_large = json.loads(args.rollback_large_report.read_text(encoding="utf-8"))
            require(new_large == reconstruct_returns(results_dir=args.rollback_large_report.parent),
                    "Foundation-return enlarged results differ from retained outcomes")
            milestone_path = args.rollback_large_report.with_name("rollback-large-sample-milestones.json")
            new_milestones = json.loads(milestone_path.read_text(encoding="utf-8"))
            require(new_milestones == reconstruct_milestones(results_dir=milestone_path.parent, study=new_large),
                    "Foundation-return milestones differ from retained outcomes")
            report = include_foundation_returns(report, new_records, new_large, new_milestones, rollback_prefix)
        output = document(report)
    except (ValueError, KeyError, TypeError, FileNotFoundError) as error:
        parser.exit(1, f"Cannot generate report: {error}\n")
    if args.check:
        if not args.output.is_file() or args.output.read_text(encoding="utf-8") != output:
            parser.exit(1, f"Report is stale: {args.output}\n")
        print(f"Report matches numerical evidence: {args.output}")
        return
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(output, encoding="utf-8")
    temporary.replace(args.output)
    print(f"Wrote {args.output}; expanded section: {len(report.split()):,} words.")


if __name__ == "__main__":
    main()
