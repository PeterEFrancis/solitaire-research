"""Exact counts for a tractable subset of de Ruiter's Type II deadlocks.

Besides the usual one-card blocker, consider the two cards of one rank and
color in different tableau piles, each with at least one card behind it. If both opposite-color cards of the next
rank, and at least one lower card of each target suit, are buried behind the
two targets collectively, neither target can be the first to move. This is a
special case of the collective locks in Johan de Ruiter's 2012 thesis,
``Counting Classes of Klondike Solitaire Configurations``, section 3.6.

The events here are indexed by target cards, not by their dealt positions.
Their first two inclusion-exclusion sums give a deterministic Bonferroni lower
bound on the probability of an unwinnable deal. All arithmetic is integral
until the final rational probabilities. No stock assumptions are used.

For the lock proof, suppose one target is the first target to depart its
original pile. Every card originally buried behind either target is still
inaccessible. The departing target can neither reach its foundation (a lower
card of its suit is inaccessible), nor a tableau support (both are
inaccessible), nor an empty column (it is not a king). Moving a larger group
does not help: a card originally underneath that target cannot have been
exposed before the target departs. This contradiction proves the lock.

For the count, each event is indexed by a distinct target card or twin pair;
target locations are summed rather than treated as separate events. For
each intersection, cards and positions are labeled. We group target
placements by membership in the two buried regions, force the support cards
into their allowed regions, and use inclusion-exclusion to require a lower
card of each target suit. An assignment of m observed positions has
probability 1/(52)_m. The resulting rational event/intersection probabilities
are exact. Finally, for the number N of satisfied events,
1_{N>0} >= N - binom(N, 2); taking expectations gives the reported bound.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import combinations, product
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time

from .standard_bounds import count_unrestricted_completion


Card = tuple[int, int]
Position = tuple[int, int]
POSITIONS = tuple((column, row) for column in range(1, 7) for row in range(1, column + 1))


@dataclass(frozen=True)
class BlockerEvent:
    targets: tuple[Card, ...]

    def __post_init__(self) -> None:
        if len(self.targets) not in (1, 2) or any(not 0 <= suit < 4 or not 2 <= rank <= 12 for suit, rank in self.targets):
            raise ValueError("one target or a same-color equal-rank pair, with ranks 2..12, required")
        if len(self.targets) == 2:
            (left_suit, left_rank), (right_suit, right_rank) = self.targets
            if left_rank != right_rank or abs(left_suit - right_suit) != 2:
                raise ValueError("twin targets must be distinct cards of the same color and rank")

    @property
    def supports(self) -> tuple[Card, Card]:
        suit, rank = self.targets[0]
        return tuple((other, rank + 1) for other in range(4) if other % 2 != suit % 2)


def event_holds(event: BlockerEvent, tableau: tuple[tuple[Card, ...], ...]) -> bool:
    """Check a lock in a bottom-to-top initial tableau, ignoring the stock."""
    locations = {card: (column, row) for column, pile in enumerate(tableau) for row, card in enumerate(pile)}
    if any(card not in locations for card in event.targets):
        return False
    target_locations = tuple(locations[card] for card in event.targets)
    if len(target_locations) == 2:
        if target_locations[0][0] == target_locations[1][0] or any(row == 0 for _column, row in target_locations):
            return False
    buried = {card for column, row in target_locations for card in tableau[column][:row]}
    return set(event.supports) <= buried and all(any((suit, lower) in buried for lower in range(1, rank)) for suit, rank in event.targets)


def blocker_events(*, include_single: bool = True, include_twin: bool = True) -> tuple[BlockerEvent, ...]:
    events = []
    if include_single:
        events.extend(BlockerEvent(((suit, rank),)) for suit in range(4) for rank in range(2, 13))
    if include_twin:
        events.extend(BlockerEvent(((color, rank), (color + 2, rank))) for color in range(2) for rank in range(2, 13))
    return tuple(events)


def _pattern(events: tuple[BlockerEvent, ...]) -> tuple[tuple[int, ...], ...]:
    indices: dict[Card, int] = {}
    return tuple(tuple(indices.setdefault(card, len(indices)) for card in event.targets) for event in events)


@cache
def geometry_counts(pattern: tuple[tuple[int, ...], ...]) -> tuple[tuple[tuple[int, int, int], tuple[int, ...], int], ...]:
    """Group all legal target placements by the two buried-region masks.

    A row is the number of cards originally buried behind its target. The
    targets' own positions are removed from the three sets of fill positions.
    Fixed target masks retain which other lock can bury a target card.
    """
    target_count = max(index for event in pattern for index in event) + 1
    domains = []
    for index in range(target_count):
        is_single = any(event == (index,) for event in pattern)
        domains.append(tuple(p for p in POSITIONS if p[1] >= (3 if is_single else 1)))
    counts: Counter[tuple[tuple[int, int, int], tuple[int, ...]]] = Counter()
    for locations in product(*domains):
        if len(set(locations)) != target_count:
            continue
        if any(len(event) == 2 and locations[event[0]][0] == locations[event[1]][0] for event in pattern):
            continue
        regions = tuple(frozenset((locations[index][0], row) for index in event for row in range(locations[index][1])) for event in pattern)
        fixed = set(locations)
        union = set().union(*regions)
        masks = Counter(sum((1 << i) for i, region in enumerate(regions) if position in region) for position in union - fixed)
        fixed_masks = tuple(sum((1 << i) for i, region in enumerate(regions) if position in region) for position in locations)
        counts[((masks[1], masks[2], masks[3]), fixed_masks)] += 1
    return tuple((shape, fixed_masks, count) for (shape, fixed_masks), count in sorted(counts.items()))


@cache
def _fill_required(shape: tuple[int, int, int], required: tuple[tuple[int, int], ...], card_counts: tuple[int, int, int, int]) -> int:
    """Assign required cards to region classes, then fill unrestricted slots."""
    if not required:
        return count_unrestricted_completion(shape, card_counts[0], card_counts[1], card_counts[2])
    need, forbid = required[0]
    result = 0
    for mask in (1, 2, 3):
        if mask & need != need or mask & forbid:
            continue
        available = shape[mask - 1]
        if available:
            reduced = list(shape)
            reduced[mask - 1] -= 1
            result += available * _fill_required(tuple(reduced), required[1:], card_counts)
    return result


@cache
def _constraint_count(pattern: tuple[tuple[int, ...], ...], fixed_require: tuple[int, ...], fixed_forbid: tuple[int, ...], required: tuple[tuple[int, int], ...], card_counts: tuple[int, int, int, int]) -> tuple[tuple[int, int], ...]:
    """Counts by observed-position total for one lower-card IE term."""
    counts: Counter[int] = Counter()
    target_count = len(fixed_require)
    for shape, fixed_masks, frequency in geometry_counts(pattern):
        if any(mask & need != need or mask & forbid for mask, need, forbid in zip(fixed_masks, fixed_require, fixed_forbid)):
            continue
        assignments = _fill_required(shape, required, card_counts)
        counts[target_count + sum(shape)] += frequency * assignments
    return tuple(counts.items())


@cache
def event_intersection(events: tuple[BlockerEvent, ...]) -> Fraction:
    """Exact probability of one event, or the intersection of two events."""
    if not 1 <= len(events) <= 2:
        raise ValueError("one or two events required")
    pattern = _pattern(events)
    fixed_cards = tuple(dict.fromkeys(card for event in events for card in event.targets))
    support_masks: dict[Card, int] = {}
    lower_conditions = []
    for index, event in enumerate(events):
        bit = 1 << index
        for support in event.supports:
            support_masks[support] = support_masks.get(support, 0) | bit
        lower_conditions.extend((suit, rank, bit) for suit, rank in event.targets)
    required_cards = tuple(sorted(set(support_masks) - set(fixed_cards)))
    excluded = set(fixed_cards) | set(required_cards)
    counts: Counter[int] = Counter()
    for subset in range(1 << len(lower_conditions)):
        def forbidden(card: Card) -> int:
            suit, rank = card
            mask = 0
            for i, (lower_suit, target_rank, bit) in enumerate(lower_conditions):
                if subset & (1 << i) and suit == lower_suit and rank < target_rank:
                    mask |= bit
            return mask
        fixed_require = tuple(support_masks.get(card, 0) for card in fixed_cards)
        fixed_forbid = tuple(forbidden(card) for card in fixed_cards)
        required = tuple(sorted((support_masks[card], forbidden(card)) for card in required_cards))
        categories = Counter(forbidden((suit, rank)) for suit in range(4) for rank in range(1, 14) if (suit, rank) not in excluded)
        card_counts = tuple(categories[i] for i in range(4))
        sign = -1 if bin(subset).count("1") % 2 else 1
        for observed, count in _constraint_count(pattern, fixed_require, fixed_forbid, required, card_counts):
            counts[observed] += sign * count
    probability = sum((Fraction(count, math.perm(52, observed)) for observed, count in counts.items()), Fraction())
    if probability < 0:
        raise AssertionError("negative intersection")
    return probability


def bonferroni_components(*, include_single: bool = True, include_twin: bool = True, progress: bool = False) -> tuple[Fraction, Fraction]:
    events = blocker_events(include_single=include_single, include_twin=include_twin)
    first = sum((event_intersection((event,)) for event in events), Fraction())
    second = Fraction()
    pairs = tuple(combinations(events, 2))
    started = time.monotonic()
    for index, pair in enumerate(pairs):
        second += event_intersection(pair)
        if progress and (index + 1) % 100 == 0:
            print(f"pairs {index + 1}/{len(pairs)}; {time.monotonic() - started:.1f}s", file=sys.stderr, flush=True)
    return first, second


def sample_moments(games: int, seed: int, *, include_single: bool = True, include_twin: bool = True) -> dict:
    """Independent bitset implementation for a Monte Carlo sanity check.

    This samples the event multiplicity, its binomial second moment and their
    union; it is not used in the deterministic probability bound.
    """
    if games < 1:
        raise ValueError("positive sample size required")
    rng = random.Random(seed)
    prepared = []
    for event in blocker_events(include_single=include_single, include_twin=include_twin):
        targets = tuple(suit * 13 + rank - 1 for suit, rank in event.targets)
        supports = sum(1 << (suit * 13 + rank - 1) for suit, rank in event.supports)
        lowers = tuple(((1 << (rank - 1)) - 1) << (suit * 13) for suit, rank in event.targets)
        prepared.append((targets, supports, lowers))
    counts: Counter[int] = Counter()
    for _ in range(games):
        deck = list(range(52))
        rng.shuffle(deck)
        columns = [-1] * 52
        prefixes = [0] * 52
        cursor = 0
        for column in range(7):
            buried = 0
            for _row in range(column + 1):
                card = deck[cursor]
                cursor += 1
                columns[card] = column
                prefixes[card] = buried
                buried |= 1 << card
        multiplicity = 0
        for targets, supports, lowers in prepared:
            if any(columns[card] < 0 for card in targets):
                continue
            if len(targets) == 2 and columns[targets[0]] == columns[targets[1]]:
                continue
            if len(targets) == 2 and any(prefixes[card] == 0 for card in targets):
                continue
            buried = prefixes[targets[0]]
            if len(targets) == 2:
                buried |= prefixes[targets[1]]
            if buried & supports == supports and all(buried & lower for lower in lowers):
                multiplicity += 1
        counts[multiplicity] += 1
    return {
        "method": "independent Python bitset predicate; random.Random.shuffle",
        "games": games,
        "seed": seed,
        "event_multiplicity_counts": dict(sorted(counts.items())),
        "first_moment": sum(k * count for k, count in counts.items()) / games,
        "second_binomial_moment": sum(math.comb(k, 2) * count for k, count in counts.items()) / games,
        "union_rate": 1 - counts[0] / games,
        "used_in_deterministic_bound": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--single-only", action="store_true")
    parser.add_argument("--twin-only", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--sample-games", type=int, default=0)
    parser.add_argument("--seed", type=int, default=20261120)
    args = parser.parse_args()
    if args.single_only and args.twin_only:
        parser.error("choose at most one family")
    started = time.perf_counter()
    options = dict(include_single=not args.twin_only, include_twin=not args.single_only)
    first, second = bonferroni_components(**options, progress=args.progress)
    lower = first - second
    result = {
        "method": "exact first two inclusion-exclusion sums; Bonferroni lower bound",
        "event_families": {"single_card": options["include_single"], "same_color_equal_rank_pair": options["include_twin"]},
        "event_count": len(blocker_events(**options)),
        "twin_position_restriction": "different tableau columns; each target has at least one initially buried card",
        "rule_scope": "52-card standard tableau; alternating colors; only kings fill empty columns; foundation ascending by suit; arbitrary stock rules",
        "first_sum": str(first),
        "second_sum": str(second),
        "first_sum_decimal": float(first),
        "second_sum_decimal": float(second),
        "loss_lower_fraction": str(lower),
        "loss_lower": float(lower),
        "solvability_upper": float(1 - lower),
        "elapsed_count_seconds": time.perf_counter() - started,
        "literature": {
            "source": "Johan de Ruiter (2012), Counting Classes of Klondike Solitaire Configurations, sections 3.1 and 3.6",
            "url": "https://theses.liacs.nl/pdf/2012-09JohandeRuiter.pdf",
            "scope": "Known Type I family plus a restricted two-lock subset of known Type II; no claim of a new deadlock family",
        },
        "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (Path(__file__), Path(__file__).with_name("standard_bounds.py"))},
    }
    if args.sample_games:
        result["independent_monte_carlo_check"] = sample_moments(args.sample_games, args.seed, **options)
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
