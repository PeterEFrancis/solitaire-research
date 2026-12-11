"""Condition on an exactly counted, certainly losing class of deals.

If a known class A has probability a and cannot win, then p=(1-a)q,
where q is winnability conditional on being outside A. Conditional on the
number n0 of IID sample deals outside A, their win count is Binomial(n0,q).
Thus any conditional binomial interval, scaled by exact 1-a, is an interval
for p. This does not require the sampled frequency of A to equal a.

The Type-I class and exact mass below are due to de Ruiter (2012), sections
3.1 and 3.5. This module supplies the statistical use of that known count.
For consecutively seeded published deals the IID Monte Carlo interpretation
is an assumption, just as in the original published confidence interval.
"""

from __future__ import annotations

from fractions import Fraction
import math

from .binomial_certificate import binomial_tail_upper
from .matched_statistics import clopper_pearson_range
from .published_klondike import wilson_interval


TYPE_I_MASS = Fraction(
    21649537217724514188460974601,
    1833045925909798584842457600000,
)


def _outward(value: Fraction, *, up: bool) -> float:
    result = float(value)
    represented = Fraction(result)
    if (up and represented < value) or (not up and represented > value):
        result = math.nextafter(result, math.inf if up else -math.inf)
    return result


def known_loss_interval(
    deals: int,
    inside_loss_class: int,
    minimum_wins: int,
    maximum_wins: int,
    *,
    known_loss_mass: Fraction = TYPE_I_MASS,
    confidence: float = .95,
    method: str = "clopper-pearson",
) -> dict:
    """Conservative envelope over possible completed sample win counts.

    Every actual sample win must be outside the known loss class. Existing
    lower/upper counts may be retained without knowing which unresolved
    published seeds were subsequently classified. No overlap is added twice.
    """
    if any(type(value) is not int for value in
           (deals, inside_loss_class, minimum_wins, maximum_wins)):
        raise ValueError("integer counts required")
    outside = deals - inside_loss_class
    if deals < 1 or not 0 <= inside_loss_class <= deals:
        raise ValueError("invalid stratum size")
    if not 0 <= minimum_wins <= maximum_wins <= outside:
        raise ValueError("win count range conflicts with certainly losing stratum")
    if not isinstance(known_loss_mass, Fraction) or not 0 <= known_loss_mass < 1:
        raise ValueError("exact rational known loss mass in [0,1) required")
    if not 0 < confidence < 1:
        raise ValueError("invalid confidence")
    if method not in ("clopper-pearson", "wilson"):
        raise ValueError("unknown interval method")
    alpha = Fraction(1) - Fraction(str(confidence))
    certificates = {}
    if outside == 0:
        q_lower, q_upper = 0., 1.
    elif method == "clopper-pearson":
        q_lower, q_upper = clopper_pearson_range(
            minimum_wins, maximum_wins, outside, float(alpha),
        )
        for name, count, endpoint, upper_tail in (
            ("lower", minimum_wins, q_lower, True),
            ("upper", maximum_wins, q_upper, False),
        ):
            if (name == "lower" and count == 0) or (name == "upper" and count == outside):
                continue  # A support boundary needs no tail inversion.
            rational = Fraction(endpoint)
            certificate = binomial_tail_upper(
                outside, count, rational.numerator, rational.denominator,
                upper=upper_tail,
            )
            if certificate > alpha / 2:
                raise ArithmeticError("conditional binomial endpoint certification failed")
            certificates[name] = {
                "endpoint_exact": str(rational),
                "tail_event": f"X {'>=' if upper_tail else '<='} {count}",
                "tail_probability_upper_bound_exact": str(certificate),
                "tail_probability_upper_bound": _outward(certificate, up=True),
                "required_upper_bound_exact": str(alpha / 2),
            }
    else:
        q_lower = wilson_interval(minimum_wins, outside, confidence)[0]
        q_upper = wilson_interval(maximum_wins, outside, confidence)[1]

    complement_mass = 1 - known_loss_mass
    lower_rational = complement_mass * Fraction(q_lower)
    upper_rational = complement_mass * Fraction(q_upper)
    lower = _outward(lower_rational, up=False)
    upper = _outward(upper_rational, up=True)
    return {
        "method": f"exact known-loss-stratum calibration of conservative {method} envelope",
        "confidence": confidence,
        "finite_sample_coverage_under_IID": method == "clopper-pearson",
        "deals": deals,
        "inside_certain_loss_class": inside_loss_class,
        "outside_class_deals": outside,
        "complete_sample_win_count_range": [minimum_wins, maximum_wins],
        "known_loss_probability_exact": str(known_loss_mass),
        "known_loss_probability": float(known_loss_mass),
        "conditional_winnability_interval": [q_lower, q_upper],
        "conditional_endpoint_certificates": certificates,
        "scaled_endpoint_rationals": [str(lower_rational), str(upper_rational)],
        "winnability_interval": [lower, upper],
        "midpoint_percent": 50 * (lower + upper),
        "half_width_percentage_points": 50 * (upper - lower),
        "sampling_assumption": "IID-uniform deals; for the published consecutively seeded sample this is the original Monte Carlo interpretation, not a proved property of the generator",
        "classification_assumption": "Every deal in the exactly counted class A is unwinnable under the matched full rules",
    }
