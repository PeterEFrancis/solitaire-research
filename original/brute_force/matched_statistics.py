"""Confidence intervals with independent audits of fallible solver labels.

The experiment fixes an IID-uniform sample of deals. Every phase-one win has
an independently checked legal solution. A simple random sample without
replacement from all remaining deals receives trusted ground-truth audits.
Unfinished audits are counted as possible wins for the upper endpoint and as
possible losses for the lower endpoint. Hypergeometric inversion bounds the
unseen count; Clopper--Pearson inversion then bounds full-game winnability.

The union bound allocates alpha_sampling + alpha_audit total error probability.
No assumption that the fast solver's loss decisions are correct is required.
"""

from __future__ import annotations

from fractions import Fraction
import math

from .binomial_certificate import binomial_tail_upper


def _counts(population: int, sample: int, successes: int) -> None:
    if any(type(value) is not int for value in (population, sample, successes)):
        raise ValueError("counts must be integers")
    if not 0 <= successes <= sample <= population:
        raise ValueError("require 0 <= successes <= sample <= population")


def hypergeom_cdf_numerator(population: int, true_successes: int, sample: int, observed: int) -> tuple[int, int]:
    """Exact integer numerator/denominator for P(X <= observed)."""
    _counts(population, sample, max(0, min(observed, sample)))
    if type(true_successes) is not int or not 0 <= true_successes <= population:
        raise ValueError("invalid true success count")
    denominator = math.comb(population, sample)
    if observed < 0:
        return 0, denominator
    if observed >= min(sample, true_successes):
        return denominator, denominator
    first = max(0, sample - (population - true_successes))
    last = min(observed, sample, true_successes)
    if first > last:
        return 0, denominator
    term = math.comb(true_successes, first) * math.comb(population - true_successes, sample - first)
    numerator = term
    for index in range(first, last):
        term = term * (true_successes - index) * (sample - index) // (
            (index + 1) * (population - true_successes - sample + index + 1)
        )
        numerator += term
    return numerator, denominator


def hypergeom_upper(population: int, sample: int, observed: int, alpha=Fraction(1, 200)) -> int:
    """One-sided upper bound on a finite population's total successes.

    A fast SciPy search proposes the discrete quantile. Exact integer tail
    comparisons certify and, if needed, adjust the final boundary. SciPy is
    numerical convenience here, not the coverage argument.
    """
    _counts(population, sample, observed)
    alpha = Fraction(str(alpha)) if not isinstance(alpha, Fraction) else alpha
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between zero and one")
    if sample == 0 or observed == sample:
        return population
    from scipy.stats import hypergeom

    low, high = observed, population - sample + observed
    while low < high:
        middle = (low + high + 1) // 2
        if hypergeom.cdf(observed, population, middle, sample) > float(alpha):
            low = middle
        else:
            high = middle - 1
    proposed = low

    def accepted(total: int) -> bool:
        numerator, denominator = hypergeom_cdf_numerator(population, total, sample, observed)
        return numerator * alpha.denominator > denominator * alpha.numerator

    while proposed > observed and not accepted(proposed):
        proposed -= 1
    while proposed < population - sample + observed and accepted(proposed + 1):
        proposed += 1
    if not accepted(proposed):
        raise ArithmeticError("hypergeometric boundary certification failed")
    return proposed


def hypergeom_interval(population: int, sample: int, minimum_observed: int, maximum_observed: int, alpha=Fraction(1, 100)) -> tuple[int, int]:
    """Conservative two-sided interval when some audit labels are unresolved."""
    _counts(population, sample, minimum_observed)
    _counts(population, sample, maximum_observed)
    if minimum_observed > maximum_observed:
        raise ValueError("audit lower count exceeds upper count")
    alpha = Fraction(str(alpha)) if not isinstance(alpha, Fraction) else alpha
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between zero and one")
    lower = population - hypergeom_upper(population, sample, sample - minimum_observed, alpha / 2)
    upper = hypergeom_upper(population, sample, maximum_observed, alpha / 2)
    return lower, upper


def clopper_pearson_range(minimum_wins: int, maximum_wins: int, deals: int, alpha: float = .04) -> tuple[float, float]:
    """Binomial interval enclosing every possible completed sample count."""
    _counts(deals, deals, minimum_wins)
    _counts(deals, deals, maximum_wins)
    if deals < 1 or minimum_wins > maximum_wins or not 0 < alpha < 1:
        raise ValueError("invalid sample range or alpha")
    from scipy.stats import beta

    lower = 0.0 if minimum_wins == 0 else float(beta.ppf(alpha / 2, minimum_wins, deals - minimum_wins + 1))
    upper = 1.0 if maximum_wins == deals else float(beta.ppf(1 - alpha / 2, maximum_wins + 1, deals - maximum_wins))
    # The numerical beta quantiles only propose endpoints. Directed-rounding
    # rational-p binomial-tail certificates establish their actual coverage.
    scale = 10**12
    low_grid = max(0, math.floor(lower * scale) - 1)
    high_grid = min(scale, math.ceil(upper * scale) + 1)
    tail_limit = Fraction(str(alpha)) / 2
    while minimum_wins and binomial_tail_upper(deals, minimum_wins, low_grid, scale, upper=True) > tail_limit:
        low_grid = max(0, low_grid - 1)
    while maximum_wins < deals and binomial_tail_upper(deals, maximum_wins, high_grid, scale, upper=False) > tail_limit:
        high_grid = min(scale, high_grid + 1)
    low_float, high_float = low_grid / scale, high_grid / scale
    # The represented binary floats must also remain outside the certified
    # exact grid rationals, rather than rounding a boundary inward.
    return (
        0.0 if low_grid == 0 else math.nextafter(low_float, -math.inf),
        1.0 if high_grid == scale else math.nextafter(high_float, math.inf),
    )


def audited_interval(deals: int, verified_wins: int, audit_wins: int, audit_losses: int, audit_unknown: int, *, alpha_sampling: float = .04, alpha_audit: float = .01) -> dict:
    """Combine verified wins, a random negative-stratum audit, and sampling.

    Audit wins were *not* included in verified_wins; the audit population is
    exactly the original phase-one nonwin stratum, fixed before selecting it.
    """
    _counts(deals, deals, verified_wins)
    if deals < 1 or any(type(value) is not int or value < 0 for value in (audit_wins, audit_losses, audit_unknown)):
        raise ValueError("invalid audit counts")
    population = deals - verified_wins
    sample = audit_wins + audit_losses + audit_unknown
    _counts(population, sample, audit_wins)
    if not 0 < alpha_sampling < 1 or not 0 < alpha_audit < 1 or alpha_sampling + alpha_audit >= 1:
        raise ValueError("invalid error allocation")
    lower_missed, upper_missed = hypergeom_interval(population, sample, audit_wins, audit_wins + audit_unknown, alpha_audit)
    lower_count, upper_count = verified_wins + lower_missed, verified_wins + upper_missed
    lower, upper = clopper_pearson_range(lower_count, upper_count, deals, alpha_sampling)
    return {
        "method": "finite-population hypergeometric audit plus conservative Clopper-Pearson sample interval",
        "deals": deals,
        "phase_one_verified_wins": verified_wins,
        "audit_population": population,
        "audit_sample": sample,
        "audit_verified_wins": audit_wins,
        "audit_verified_losses": audit_losses,
        "audit_unresolved": audit_unknown,
        "missed_wins_count_interval": [lower_missed, upper_missed],
        "complete_sample_win_count_interval": [lower_count, upper_count],
        "alpha_sampling": alpha_sampling,
        "alpha_audit": alpha_audit,
        "confidence_at_least": 1 - alpha_sampling - alpha_audit,
        "winnability_interval": [lower, upper],
        "midpoint_percent": 50 * (lower + upper),
        "half_width_percentage_points": 50 * (upper - lower),
        "assumptions": [
            "IID-uniform deals, or the stated Monte Carlo interpretation of their random generator",
            "audit is a simple random sample without replacement from the fixed original nonwin stratum",
            "every counted win has a valid independent legal replay",
            "every counted audit loss has a trustworthy complete proof; all other audit outcomes remain unresolved",
        ],
    }


def pooled_audited_interval(new_deals: int, new_verified_wins: int, audit_wins: int, audit_losses: int, audit_unknown: int, *, baseline_deals: int, baseline_known_wins: int, baseline_known_losses: int, alpha_sampling: float = .04, alpha_audit: float = .01) -> dict:
    """Pool a fixed published cohort with an independently sampled new cohort.

    Only NEW nonwins form the audit population. Published unknown outcomes
    remain an additional range; they are never implicitly included in an
    audit selected from a different population.
    """
    _counts(baseline_deals, baseline_deals, baseline_known_wins)
    _counts(baseline_deals, baseline_deals, baseline_known_losses)
    if baseline_known_wins + baseline_known_losses > baseline_deals:
        raise ValueError("published labels overlap")
    fresh = audited_interval(new_deals, new_verified_wins, audit_wins, audit_losses, audit_unknown,
                             alpha_sampling=alpha_sampling, alpha_audit=alpha_audit)
    missed_low, missed_high = fresh["missed_wins_count_interval"]
    lower_count = baseline_known_wins + new_verified_wins + missed_low
    upper_count = baseline_deals - baseline_known_losses + new_verified_wins + missed_high
    total = baseline_deals + new_deals
    lower, upper = clopper_pearson_range(lower_count, upper_count, total, alpha_sampling)
    return {
        **fresh,
        "method": "published fixed-cohort count range plus separately audited new cohort; conservative Clopper-Pearson interval",
        "deals": total,
        "new_deals": new_deals,
        "new_phase_one_verified_wins": new_verified_wins,
        "baseline_deals": baseline_deals,
        "baseline_known_wins": baseline_known_wins,
        "baseline_known_losses": baseline_known_losses,
        "baseline_unresolved": baseline_deals - baseline_known_wins - baseline_known_losses,
        "complete_sample_win_count_interval": [lower_count, upper_count],
        "winnability_interval": [lower, upper],
        "midpoint_percent": 50 * (lower + upper),
        "half_width_percentage_points": 50 * (upper - lower),
        "assumptions": fresh["assumptions"] + [
            "published baseline classifications are correct and their fixed cohort has the stated IID-uniform Monte Carlo interpretation",
            "new cohort size is fixed before inspecting any new study outcomes and its deals are independent of the published cohort",
            "the audit is drawn only from the frozen NEW nonwin stratum",
        ],
    }
