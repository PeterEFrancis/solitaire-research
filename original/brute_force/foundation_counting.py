"""Exact counts of foundation-only wins using braid numbers.

The recurrence is the multivariate Cartier--Foata trace identity for the
rook graph: letters (initial pile, final pile) commute exactly when neither
coordinate agrees.  This is an application of a known trace identity, not
a claim that the identity itself is new.
"""

from __future__ import annotations

import argparse
from collections import Counter
from functools import cache
from itertools import combinations
import json
import math
from pathlib import Path
import time


def normalized(heights: tuple[int, ...]) -> tuple[int, ...]:
    if any(height < 0 for height in heights):
        raise ValueError("pile heights must be nonnegative")
    return tuple(sorted(height for height in heights if height))


@cache
def decrements(heights: tuple[int, ...], size: int) -> tuple[tuple[tuple[int, ...], int], ...]:
    """Subtract one from a subset of piles, combining indistinguishable shapes."""
    counts: Counter[tuple[int, ...]] = Counter()
    for selected in combinations(range(len(heights)), size):
        result = list(heights)
        for index in selected:
            result[index] -= 1
        counts[normalized(tuple(result))] += 1
    return tuple(counts.items())


def braid_count(source: tuple[int, ...], destination: tuple[int, ...]) -> int:
    """Number of distinct destination orders obtainable by moving pile tops.

    All source cards and all source/destination piles are labeled. Heights
    may be sorted for cache identity because relabeling piles is a bijection.
    Distinct move sequences that yield identical final orders count once.
    """
    source = normalized(source)
    destination = normalized(destination)
    if sum(source) != sum(destination):
        return 0
    return _canonical_braid_count(source, destination)


def _canonical_braid_count(source: tuple[int, ...], destination: tuple[int, ...]) -> int:
    # Internal decrement shapes are already normalized and have equal totals.
    # Avoid sorting and rechecking them on every cached recursive transition.
    if (len(destination), destination) < (len(source), source):
        source, destination = destination, source
    return _braid_count(source, destination)


@cache
def _braid_count(source: tuple[int, ...], destination: tuple[int, ...]) -> int:
    if not source:
        return 1
    if source == (1,) * len(source):
        return math.factorial(len(source))
    if len(source) == 1:
        return math.factorial(source[0]) // math.prod(math.factorial(h) for h in destination)
    total = 0
    for size in range(1, min(len(source), len(destination)) + 1):
        coefficient = (-1) ** (size + 1) * math.factorial(size)
        for next_source, source_multiplicity in decrements(source, size):
            for next_destination, destination_multiplicity in decrements(destination, size):
                total += coefficient * source_multiplicity * destination_multiplicity * _canonical_braid_count(
                    next_source, next_destination
                )
    if total < 0:
        raise ArithmeticError("negative braid count")
    return total


def bounded_partitions(total: int, length: int, maximum: int, minimum: int = 0):
    """Nondecreasing fixed-length tuples with the specified sum."""
    if length == 0:
        if total == 0:
            yield ()
        return
    for first in range(max(minimum, total - (length - 1) * maximum), min(maximum, total // length) + 1):
        for rest in bounded_partitions(total - first, length - 1, maximum, first):
            yield (first,) + rest


def foundation_only_count(n: int = 13, suits: int = 4, tableau: tuple[int, ...] = tuple(range(1, 8))) -> dict:
    """Count ordered deals winning with only foundation moves and a free reserve.

    Draw-one unlimited-recycle stock is equivalent to this reserve. Cards
    face down in tableau retain their order and must be uncovered normally.
    """
    if n < 1 or suits < 1 or any(height < 0 for height in tableau):
        raise ValueError("invalid deck or tableau")
    stock_cards = n * suits - sum(tableau)
    if stock_cards < 0:
        raise ValueError("tableau exceeds deck size")
    nonsingletons = tuple(sorted(height for height in tableau if height > 1))
    singleton_count = stock_cards + sum(height == 1 for height in tableau)
    numerator_without_singleton_factorial = 0
    shapes = 0
    for destination in bounded_partitions(sum(nonsingletons), suits, n):
        multiplicity = math.factorial(suits) // math.prod(math.factorial(count) for count in Counter(destination).values())
        ways_to_interleave = math.prod(math.comb(n, height) for height in destination)
        numerator_without_singleton_factorial += multiplicity * ways_to_interleave * braid_count(nonsingletons, destination)
        shapes += 1
    count = math.factorial(singleton_count) * numerator_without_singleton_factorial
    denominator = math.factorial(n * suits)
    divisor = math.gcd(count, denominator)
    return {
        "n": n,
        "suits": suits,
        "tableau": list(tableau),
        "stock_cards": stock_cards,
        "rule_scope": "foundation-only moves, unrestricted reserve (draw-one unlimited recycles)",
        "winning_ordered_deals": str(count),
        "all_ordered_deals": str(denominator),
        "probability_numerator": str(count // divisor),
        "probability_denominator": str(denominator // divisor),
        "probability": count / denominator,
        "destination_shapes": shapes,
        "braid_cache": _braid_count.cache_info()._asdict(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=13)
    parser.add_argument("--suits", type=int, default=4)
    parser.add_argument("--tableau", default="1,2,3,4,5,6,7")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    result = foundation_only_count(args.n, args.suits, tuple(map(int, args.tableau.split(","))))
    result["elapsed_seconds"] = time.perf_counter() - started
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
