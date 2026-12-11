"""Directed-rounding upper certificates for binomial tail probabilities.

Normalize the mode's probability to one, propagate upper/lower relative
probabilities using exact rational recurrences with directed Decimal rounding,
and bound truncated tails by decreasing-ratio geometric series. Dividing an
upper numerator by a lower normalizer gives a rigorous tail upper bound.
This does not use a floating-point beta or binomial distribution routine.
"""

from __future__ import annotations

from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction


def binomial_tail_upper(n: int, observed: int, p_numerator: int, p_denominator: int, *, upper: bool) -> Fraction:
    """Certify P(X >= observed) or P(X <= observed) at rational p."""
    if any(type(value) is not int for value in (n, observed, p_numerator, p_denominator)):
        raise ValueError("integer arguments required")
    if n < 0 or p_denominator < 1 or not 0 <= p_numerator <= p_denominator:
        raise ValueError("invalid binomial parameters")

    def includes(k: int) -> bool:
        return k >= observed if upper else k <= observed

    if p_numerator == 0:
        return Fraction(int(includes(0)))
    if p_numerator == p_denominator:
        return Fraction(int(includes(n)))
    if (upper and observed <= 0) or (not upper and observed >= n):
        return Fraction(1)
    if (upper and observed > n) or (not upper and observed < 0):
        return Fraction(0)

    down = Context(prec=70, rounding=ROUND_FLOOR)
    up = Context(prec=70, rounding=ROUND_CEILING)
    one = Decimal(1)
    epsilon = Decimal("1e-50")
    mode = min(n, (n + 1) * p_numerator // p_denominator)
    normalizer_low = one
    numerator_up = Decimal(int(includes(mode)))
    missing_up = Decimal(0)

    def add_direction(direction: int) -> None:
        nonlocal normalizer_low, numerator_up, missing_up
        k = mode
        term_low = term_up = one
        while (k < n if direction == 1 else k > 0):
            if direction == 1:
                ratio_numerator = (n - k) * p_numerator
                ratio_denominator = (k + 1) * (p_denominator - p_numerator)
            else:
                ratio_numerator = k * (p_denominator - p_numerator)
                ratio_denominator = (n - k + 1) * p_numerator
            term_low = down.divide(down.multiply(term_low, Decimal(ratio_numerator)), Decimal(ratio_denominator))
            term_up = up.divide(up.multiply(term_up, Decimal(ratio_numerator)), Decimal(ratio_denominator))
            k += direction
            normalizer_low = down.add(normalizer_low, term_low)
            if includes(k):
                numerator_up = up.add(numerator_up, term_up)
            if term_up < epsilon:
                if direction == 1:
                    next_numerator = (n - k) * p_numerator
                    next_denominator = (k + 1) * (p_denominator - p_numerator)
                else:
                    next_numerator = k * (p_denominator - p_numerator)
                    next_denominator = (n - k + 1) * p_numerator
                ratio_up = up.divide(Decimal(next_numerator), Decimal(next_denominator))
                if ratio_up < one:
                    denominator_low = down.subtract(one, ratio_up)
                    tail_up = up.divide(up.multiply(term_up, ratio_up), denominator_low)
                    # Adding both truncated tails even when only part belongs
                    # to the event is conservative.
                    missing_up = up.add(missing_up, tail_up)
                    return

    add_direction(-1)
    add_direction(1)
    result = up.divide(up.add(numerator_up, missing_up), normalizer_low)
    return min(Fraction(1), Fraction(result))
