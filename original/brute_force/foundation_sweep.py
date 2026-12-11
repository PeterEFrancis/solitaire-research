"""Reproduce exact foundation-only counts for the project's reduced decks.

This is a parameterized application of the existing braid recurrence, not a
claim that the individual small-deck values are new. Stock access is
unrestricted, equivalently draw one with unlimited recycles. Tableau cards
retain their initial order and must be uncovered normally.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

from .foundation_counting import foundation_only_count
from solitaire.game import DeckConfig


STANDARD_WINNING_DEALS = 794676606645357285368646657171926845962199167361584463872000000


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _source_hashes() -> dict[str, str]:
    root = Path(__file__).resolve().parents[2]
    paths = (
        "original/brute_force/foundation_sweep.py",
        "original/brute_force/foundation_counting.py",
        "original/solitaire/game.py",
    )
    return {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in paths}


def foundation_sweep(minimum_n: int = 1, maximum_n: int = 13) -> dict:
    """Keep the braid cache across sizes and return exact, auditable results."""
    if not 1 <= minimum_n <= maximum_n <= 13:
        raise ValueError("require 1 <= minimum_n <= maximum_n <= 13")
    started_at = _utc_timestamp()
    started = time.perf_counter()
    source_hashes = _source_hashes()
    rows = []
    validation = {}
    for n in range(minimum_n, maximum_n + 1):
        configuration = DeckConfig(n=n, k=2)
        t = configuration.resolved_tableau_columns()
        tableau = tuple(range(1, t + 1))
        row_started = time.perf_counter()
        result = foundation_only_count(n, configuration.suits, tableau)
        numerator = int(result["winning_ordered_deals"])
        denominator = int(result["all_ordered_deals"])
        probability = Fraction(numerator, denominator)
        if probability != Fraction(
            int(result["probability_numerator"]), int(result["probability_denominator"])
        ):
            raise AssertionError("inconsistent fraction returned by exact counter")
        if n == 1:
            if numerator != denominator or denominator != 24:
                raise AssertionError("n=1 should have all 24 deals in the family")
            validation["n1_all_deals_win"] = True
        if n == 2:
            if numerator != 28800 or denominator != 40320:
                raise AssertionError("n=2 count should be 28800/40320")
            validation["n2_28800_of_40320"] = True
        if n == 13:
            if numerator != STANDARD_WINNING_DEALS:
                raise AssertionError("n=13 differs from the independently checked standard count")
            validation["n13_matches_standard_count"] = True
        with localcontext() as context:
            context.prec = 50
            decimal_probability = Decimal(probability.numerator) / Decimal(probability.denominator)
            rows.append({
                "n": n,
                "suits": configuration.suits,
                "t": t,
                "tableau": list(tableau),
                "stock_cards": result["stock_cards"],
                "winning_ordered_deals": str(numerator),
                "all_ordered_deals": str(denominator),
                "probability_numerator": str(probability.numerator),
                "probability_denominator": str(probability.denominator),
                "probability_fraction": str(probability),
                "probability_decimal": str(decimal_probability),
                "percentage_decimal": str(100 * decimal_probability),
                "destination_shapes": result["destination_shapes"],
                "cumulative_braid_cache": result["braid_cache"],
                "elapsed_seconds": time.perf_counter() - row_started,
            })
    if source_hashes != _source_hashes():
        raise RuntimeError("a source file changed during the sweep")
    return {
        "method": "exact braid recurrence with singleton elimination; shared cache across deck sizes",
        "rule_scope": "foundation-only moves, unrestricted reserve (draw-one unlimited recycles)",
        "tableau_rule": "DeckConfig(n=n, k=2).resolved_tableau_columns(); piles have heights 1 through t",
        "minimum_n": minimum_n,
        "maximum_n": maximum_n,
        "source_sha256": source_hashes,
        "started_at_utc": started_at,
        "completed_at_utc": _utc_timestamp(),
        "elapsed_seconds": time.perf_counter() - started,
        "platform": platform.platform(),
        "python": sys.version,
        "validation": validation,
        "results": rows,
        "interpretation": "Exact size of a sufficient win family; not the full solvability rate of any deck size. No novelty claim is made for individual small-deck values.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-n", type=int, default=1)
    parser.add_argument("--max-n", type=int, default=13)
    parser.add_argument(
        "--output", type=Path,
        default=Path(__file__).resolve().parent / "results" / "foundation-family-sweep.json",
    )
    args = parser.parse_args()
    report = foundation_sweep(args.min_n, args.max_n)
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
