"""Render progress curves and their descriptive fits in the public guide."""
import hashlib
import json

from fit_progress import check_fit


def progress_section(results, profiles, table):
    from brute_force.progress_study import build_report

    raw = (results / "progress-study.json").read_bytes()
    study = json.loads(raw)
    if study != build_report():
        raise ValueError("Progress curves differ from retained confirmation outcomes")
    fits = json.loads((results / "progress-logistic.json").read_text())
    check_fit(study, hashlib.sha256(raw).hexdigest(), fits)

    def point(variant, kind, threshold):
        return next(row for row in variant["curves"][kind]["rows"] if row["threshold"] == threshold)

    summary = []
    for profile, (label, *_rules) in profiles.items():
        variant = study["variants"][profile]
        summary.append((label, f"{variant['wins'] / variant['sample_size']:.2%}",
                        *(f"{point(variant, kind, threshold)['win_probability']:.2%}"
                          for kind, threshold in (("foundation", 20), ("foundation", 30), ("observed", 52)))))
    sections = [
        "## Progress, winning chances, and logistic fits {#progress-and-winning}\n\n"
        "This section covers **all five variants**, using the same selected single-attempt players as the main results: "
        "the win-focused player for draw one and draw three, and the payout-focused player for Vegas. Each uses "
        "250,000 held-out deals. We replayed the frozen policies to record observations, requiring an exact match "
        "to every original win/loss and final foundation count, plus aggregate moves and cutoffs. No player was retuned.\n\n"
        "At a threshold x, each graph asks: **among attempts that reached at least x cards, what fraction eventually won?** "
        "Each deal counts once per threshold, regardless of how long it stayed there. These are fixed-policy continuation "
        "rates; they do not determine whether a different continuation could win.\n\n"
        "> **Conditional win rate = winning attempts reaching x ÷ all attempts reaching x.**\n\n"
        "The left graph counts foundation cards. The right counts **distinct cards actually observed**: the initial seven "
        "face-up tableau cards, later tableau reveals, and each exposed waste top. Previously seen cards remain counted "
        "through burial and recycling, and cards in foundations remain counted. In draw three, the other cards in a newly "
        "drawn packet are not counted until individually exposed. This assumes perfect memory and excludes deductions about "
        "unseen identities and the model's ability to peek. It measures what has been exposed during the attempt, even though "
        "the computer policy itself has access to hidden identities.\n\n"
        "All these games forbid foundation returns, so foundation counts never decrease. Cumulative observed counts never "
        "decrease either. The maximum reached can therefore be read from the final count. At 52 foundation cards the game "
        "is already won; observing all 52 cards is a different milestone.\n\n"
        + table(("Variant", "Before play", "Reached 20 foundations", "Reached 30 foundations", "Observed all 52"), summary)
        + "\n\n**These are conditional comparisons, not causal effects.** Every winner reaches every threshold, so the "
        "numerator stays fixed while the qualifying group shrinks. Both empirical curves must be nondecreasing by construction. "
        "The curves are not human win rates or optimal-play probabilities. Shading shows pointwise 95% Wilson intervals "
        "for the empirical proportions; overlapping thresholds do not provide independent observations or simultaneous bands.",
        "### Reading the logistic fits {#progress-logistic-models}\n\n"
        "We fit two simple descriptive families separately to each curve, then display the one with smaller unweighted "
        "root-mean-square error (RMSE). Both estimate two coefficients, **b** and **m**:\n\n"
        "> **p(x) ≈ c + (1 − c) / (1 + exp[−b(x − m)]).**\n\n"
        "For an **ordinary logistic**, c=0. For a **baseline-adjusted logistic**, c is fixed at that player's overall win "
        "rate. It is a lower asymptote, not a constraint that the fitted curve exactly match the first empirical point.\n\n"
        "**m** is the card count halfway between the curve's asymptotes: its fitted probability is (1+c)/2. It means a "
        "50% chance only when c=0. **b** controls steepness. In the ordinary model, each additional card multiplies the "
        "conditional odds by exp(b), and the odds double over ln(2)/b cards. With a nonzero floor, that interpretation "
        "applies to the rescaled probability q=(p−c)/(1−c), not to the actual win odds.\n\n"
        "The tables give the fitted probability at m in parentheses. Any midpoint outside the measured card-count "
        "range is an extrapolation, not a milestone reached during play.\n\n"
        "We fit foundation thresholds 0–51, excluding 52 because it is already a win, and observed thresholds 7–52. "
        "RMSE and maximum errors below are in **percentage points**. The fits and family choice describe these same data; "
        "they have not been independently validated. We do not report coefficient p-values or standard errors that would "
        "incorrectly treat the thresholds as independent trials. The exact empirical probabilities remain the primary results.",
    ]
    for profile, (label, *_rules) in profiles.items():
        variant, fitted = study["variants"][profile], fits["variants"][profile]
        coefficient_rows = []
        for kind, title in (("foundation", "Foundation cards"), ("observed", "Observed cards")):
            family = fitted["fits"][kind]["selected_model"]
            fit = fitted["fits"][kind][family]
            params = fit["parameters"]
            coefficient_rows.append((title, "Ordinary" if family == "ordinary" else "Baseline-adjusted",
                                     f"{params['floor']:.4%}", f"{params['b']:.5f}",
                                     f"{params['m']:.2f} ({fit['probability_at_core_midpoint']:.1%})",
                                     f"{fit['rmse_percentage_points']:.3f}", f"{fit['max_absolute_error_percentage_points']:.3f}"))
        all_seen = point(variant, "observed", 52)
        observed_fits = fitted["fits"]["observed"]
        observed_fit = observed_fits[observed_fits["selected_model"]]
        endpoint = next(row for row in observed_fit["comparisons"] if row["threshold"] == 52)
        caution = (
            f" **The observed-card logistic underestimates the final point by "
            f"{abs(endpoint['error_percentage_points']):.2f} percentage points**; it misses part of the "
            "sharp final increase. Use the empirical rate for this milestone."
            if endpoint["error_percentage_points"] < -5 else ""
        )
        sections.append(
            f"### {label} {{#progress-{profile.replace('_', '-')}}}\n\n"
            f"![{label}: eventual win probability against foundation cards and observed cards, with fitted logistic curves.]"
            f"(brute_force/results/{profile}-progress-logistic.png)\n\n"
            + table(("Curve", "Displayed model", "Floor c", "Slope b", "Midpoint m (win chance)", "RMSE (pp)", "Max error (pp)"), coefficient_rows)
            + f"\n\nOf **{all_seen['deals_reaching']:,} attempts** that observed all 52 cards, "
            f"**{all_seen['wins']:,} eventually won ({all_seen['win_probability']:.2%})**." + caution + " "
            f"[Empirical curves without fits](brute_force/results/{profile}-progress.png) · "
            f"[Download fitted-curve SVG](brute_force/results/{profile}-progress-logistic.svg)."
        )
    vegas = fits["variants"]["vegas"]["fits"]["foundation"]["ordinary"]
    b, m = (vegas["parameters"][key] for key in ("b", "m"))
    sections.append(
        "### Why the Vegas foundation curve looks logistic {#why-logistic}\n\n"
        f"The ordinary fit is **p(k) ≈ 1 / (1 + exp[−{b:.5f}(k − {m:.2f})])**. "
        "A memorable approximation is **p(k) ≈ 1 / (1 + 2^((20 − k)/3))**: about 50% at 20 foundation cards, "
        "with conditional odds doubling roughly every three additional cards. Its coefficients summarize this policy's "
        "attempts; they are not universal constants of Klondike.\n\n"
        "There is a direct mathematical interpretation. Let W be the number of wins and L(k) the number of losing "
        "attempts that reached at least k foundations. Then **p(k)=W/(W+L(k))**, so **p(k)/(1−p(k))=W/L(k)**. "
        "If the remaining group of losing attempts shrinks approximately exponentially with k, the odds grow "
        "approximately exponentially and p(k) looks logistic. This is an empirical explanation in terms of the "
        "distribution of failed attempts, not a proof that one extra foundation card causes a fixed benefit.\n\n"
        f"For this fit, RMSE is {vegas['rmse_percentage_points']:.3f} percentage points and maximum error is "
        f"{vegas['max_absolute_error_percentage_points']:.3f} points. The main discrepancy is near the start; "
        "a logistic also approaches 100% asymptotically, while reaching 52 foundations is an exact win. "
        "In Vegas, observing all cards can leave one-pass waste access blocked, so the observed-card curve need not "
        "approach 100% over the physically possible range. Do not extrapolate either fit beyond its card-count domain.",
    )
    sections.append(
        "### Data and reproduction\n\n"
        "The [complete progress data](brute_force/results/progress-study.json) includes every threshold's denominator, "
        "win count, probability, and interval. The [fit records](brute_force/results/progress-logistic.json) retain "
        "both descriptive families and their errors. [Replay provenance](brute_force/results/progress-study.collection.json) "
        "binds observations to the frozen study and an isolated recording build; the original engine source is preserved.\n\n"
        "From `original/`, verify with `python3 -m brute_force.progress_study --check`. From the repository root, "
        "verify fit arithmetic with `python3 scripts/fit_progress.py --check`. Generate empirical figures with "
        "`python3 scripts/plot_progress.py` (Matplotlib), or refit and render fitted figures with "
        "`python3 scripts/fit_progress.py` (SciPy and Matplotlib)."
    )
    return "\n\n".join(sections)
