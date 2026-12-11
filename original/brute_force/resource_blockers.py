"""Count a same-pile shared-resource deadlock, including exact overlaps.

The two same-color cards of rank r share only two tableau supports. Place
the twins in one initial pile, with a lower card of each twin's suit and
exactly one support behind the lower twin. Require the other support to be
outside the upper twin's buried prefix. The upper twin must depart first
onto the only external support. It cannot vacate that support until the
lower twin departs, so the lower twin never moves. Foundation rollback and
moving packed groups cannot free a resource covered by the upper twin.

This is the secondary pattern in Bjarnason, Tadepalli and Fern (2007),
``Searching Solitaire in Real Time``, section 4.1, Figure 8(b), pages 137–138:
https://web.engr.oregonstate.edu/~tadepall/papers/solitaire.pdf
It is not a claim of a new motif.
Here we restrict positions so neither target is itself a Type I blocker and
count all pairwise overlaps with the previously counted Type I/twin events.
The restriction does not exclude unrelated Type I blockers elsewhere.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import cache, lru_cache
import hashlib
from itertools import combinations, product
import json
import math
from pathlib import Path
import time

from .blocker_counting import BlockerEvent, blocker_events, bonferroni_components
from .standard_bounds import count_unrestricted_completion


Card = tuple[int, int]
Position = tuple[int, int]
ALL_POSITIONS = tuple((column, row) for column in range(7) for row in range(column + 1)) + tuple((7, row) for row in range(24))


@dataclass(frozen=True)
class ResourceEvent:
    targets: tuple[Card, Card]

    def __post_init__(self) -> None:
        if len(self.targets) != 2:
            raise ValueError("two resource-sharing targets required")
        BlockerEvent(self.targets)

    @property
    def supports(self) -> tuple[Card, Card]:
        return BlockerEvent(self.targets).supports


def resource_events() -> tuple[ResourceEvent, ...]:
    return tuple(ResourceEvent(((color, rank), (color + 2, rank))) for color in range(2) for rank in range(2, 13))


def event_holds(event: ResourceEvent, tableau: tuple[tuple[Card, ...], ...]) -> bool:
    locations = {card: (column, row) for column, pile in enumerate(tableau) for row, card in enumerate(pile)}
    if any(card not in locations for card in event.targets):
        return False
    left, right = (locations[card] for card in event.targets)
    if left[0] != right[0]:
        return False
    lower, upper = sorted((left[1], right[1]))
    buried = set(tableau[left[0]][:lower])
    upper_prefix = set(tableau[left[0]][:upper])
    supports = set(event.supports)
    return (
        len(supports & buried) == 1
        and len(supports - upper_prefix) == 1
        and all(any((suit, lower_rank) in buried for lower_rank in range(1, rank)) for suit, rank in event.targets)
    )


def _event_kind(event: BlockerEvent | ResourceEvent) -> str:
    if isinstance(event, ResourceEvent):
        return "resource"
    return "single" if len(event.targets) == 1 else "twin"


def _pattern(events: tuple) -> tuple[tuple[str, tuple[int, ...]], ...]:
    indices: dict[Card, int] = {}
    return tuple((_event_kind(event), tuple(indices.setdefault(card, len(indices)) for card in event.targets)) for event in events)


@cache
def _placements(kind: str) -> tuple[tuple[Position, ...], ...]:
    if kind == "single":
        return tuple(((column, row),) for column in range(3, 7) for row in range(3, column + 1))
    if kind == "twin":
        positions = tuple((column, row) for column in range(1, 7) for row in range(1, column + 1))
        return tuple((left, right) for left in positions for right in positions if left[0] != right[0])
    positions = tuple((column, row) for column in range(4, 7) for row in range(3, column + 1))
    return tuple((left, right) for left in positions for right in positions if left[0] == right[0] and left != right)


@cache
def geometry_counts(pattern: tuple[tuple[str, tuple[int, ...]], ...]) -> tuple:
    """Group placements by two lower-region and two exclusion-region bits.

    Bits 1 and 2 represent the buried regions containing lower foundation
    prerequisites. Bits 4 and 8 represent the prefixes under upper resource
    twins; they restrict support placement only. Unobserved exterior positions
    remain available for the required external support cards.
    """
    target_count = 1 + max(index for _kind, indices in pattern for index in indices)
    counts = Counter()
    for placement_parts in product(*(_placements(kind) for kind, _indices in pattern)):
        fixed: dict[int, Position] = {}
        valid = True
        for (_kind, indices), locations in zip(pattern, placement_parts):
            for index, location in zip(indices, locations):
                if index in fixed and fixed[index] != location:
                    valid = False
                fixed[index] = location
        if not valid or len(set(fixed.values())) != target_count:
            continue
        regions = []
        for event_index, ((kind, _indices), locations) in enumerate(zip(pattern, placement_parts)):
            bit = 1 << event_index
            if kind == "resource":
                column = locations[0][0]
                lower, upper = sorted(location[1] for location in locations)
                regions.append((bit, frozenset((column, row) for row in range(lower))))
                regions.append((bit << 2, frozenset((column, row) for row in range(upper))))
            else:
                regions.append((bit, frozenset((column, row) for column, depth in locations for row in range(depth))))

        def mask(position: Position) -> int:
            return sum(bit for bit, region in regions if position in region)

        fixed_positions = set(fixed.values())
        capacities = Counter(mask(position) for position in ALL_POSITIONS if position not in fixed_positions)
        slots = tuple(capacities[i] for i in range(16))
        fixed_masks = tuple(mask(fixed[i]) for i in range(target_count))
        counts[(slots, fixed_masks)] += 1
    return tuple((slots, fixed_masks, frequency) for (slots, fixed_masks), frequency in counts.items())


@lru_cache(maxsize=300000)
def _assign_supports(slots: tuple[int, ...], required: tuple[tuple[int, int], ...], card_counts: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    """Return assignments by remaining observed filler-position count."""
    if not required:
        shape = tuple(sum(capacity for mask, capacity in enumerate(slots) if mask & 3 == region) for region in (1, 2, 3))
        ways = count_unrestricted_completion(shape, card_counts[0], card_counts[1], card_counts[2])
        return ((sum(shape), ways),) if ways else ()
    need, forbid = required[0]
    counts = Counter()
    for mask, available in enumerate(slots):
        if not available or mask & need != need or mask & forbid:
            continue
        reduced = list(slots)
        reduced[mask] -= 1
        for observed, ways in _assign_supports(tuple(reduced), required[1:], card_counts):
            counts[observed] += available * ways
    return tuple(counts.items())


@cache
def _constraint_count(pattern: tuple, fixed_require: tuple[tuple[int, int], ...], required: tuple[tuple[int, int], ...], card_counts: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    counts = Counter()
    for slots, fixed_masks, frequency in geometry_counts(pattern):
        if any(mask & need != need or mask & forbid for mask, (need, forbid) in zip(fixed_masks, fixed_require)):
            continue
        for fillers, ways in _assign_supports(slots, required, card_counts):
            observed = len(fixed_require) + len(required) + fillers
            counts[observed] += frequency * ways
    return tuple(counts.items())


@cache
def event_intersection(events: tuple) -> Fraction:
    """Exact one/two-event probability, with at least one resource event."""
    if not 1 <= len(events) <= 2 or not any(isinstance(event, ResourceEvent) for event in events):
        raise ValueError("one or two events, including a resource event, required")
    pattern = _pattern(events)
    fixed_cards = tuple(dict.fromkeys(card for event in events for card in event.targets))
    lower_conditions = []
    for index, event in enumerate(events):
        lower_conditions.extend((suit, rank, 1 << index) for suit, rank in event.targets)
    counts = Counter()
    resource_indices = tuple(index for index, event in enumerate(events) if isinstance(event, ResourceEvent))
    # Each branch specifies which support is buried. The branches are disjoint.
    for choices in product((0, 1), repeat=len(resource_indices)):
        choices = dict(zip(resource_indices, choices))
        supports: dict[Card, tuple[int, int]] = {}
        for index, event in enumerate(events):
            bit = 1 << index
            for support_index, card in enumerate(event.supports):
                need, forbid = supports.get(card, (0, 0))
                if isinstance(event, ResourceEvent) and support_index != choices[index]:
                    forbid |= bit << 2
                else:
                    need |= bit
                supports[card] = need, forbid
        required_cards = tuple(sorted(set(supports) - set(fixed_cards)))
        excluded = set(fixed_cards) | set(required_cards)
        for subset in range(1 << len(lower_conditions)):
            def forbidden(card: Card) -> int:
                suit, rank = card
                result = 0
                for i, (target_suit, target_rank, bit) in enumerate(lower_conditions):
                    if subset & (1 << i) and suit == target_suit and rank < target_rank:
                        result |= bit
                return result
            fixed_require = tuple((supports.get(card, (0, 0))[0], supports.get(card, (0, 0))[1] | forbidden(card)) for card in fixed_cards)
            required = tuple(sorted(((supports[card][0], supports[card][1] | forbidden(card)) for card in required_cards), key=lambda item: (-bool(item[0]), item)))
            categories = Counter(forbidden((suit, rank)) for suit in range(4) for rank in range(1, 14) if (suit, rank) not in excluded)
            card_counts = tuple(categories[i] for i in range(4))
            sign = -1 if bin(subset).count("1") % 2 else 1
            for observed, ways in _constraint_count(pattern, fixed_require, required, card_counts):
                counts[observed] += sign * ways
    result = sum((Fraction(count, math.perm(52, observed)) for observed, count in counts.items()), Fraction())
    if result < 0:
        raise ArithmeticError("negative event intersection")
    return result


def first_sum_closed_form() -> Fraction:
    result = Fraction()
    for rank in range(2, 13):
        lower_cards = rank - 1
        for column in range(4, 7):
            for lower in range(3, column):
                for upper in range(lower + 1, column + 1):
                    free = lower - 1
                    fills = math.perm(48, free) - 2 * math.perm(48 - lower_cards, free) + math.perm(48 - 2 * lower_cards, free)
                    result += 4 * Fraction(2 * lower * (51 - upper) * fills, math.perm(52, lower + 3))
    return result


@cache
def resource_components() -> tuple[Fraction, Fraction, Fraction]:
    """Return resource marginals, old/resource pairs, and resource pairs."""
    resources = resource_events()
    first = sum((event_intersection((event,)) for event in resources), Fraction())
    if first != first_sum_closed_form():
        raise ArithmeticError("marginal count differs from closed form")
    old = blocker_events()
    cross = sum((event_intersection((resource, prior)) for resource in resources for prior in old), Fraction())
    pairs = sum((event_intersection(pair) for pair in combinations(resources, 2)), Fraction())
    return first, cross, pairs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    started = time.perf_counter()
    first, cross, pairs = resource_components()
    old_first, old_second = bonferroni_components()
    previous = old_first - old_second
    baseline = Path(__file__).with_name("results") / "standard-twin-blocker-bound.json"
    if baseline.exists() and Fraction(json.loads(baseline.read_text())["loss_lower_fraction"]) != previous:
        raise ArithmeticError("recomputed baseline differs from saved record")
    lower = previous + first - cross - pairs
    event_count = len(resource_events()) + len(blocker_events())
    result = {
        "method": "exact second-order Bonferroni count after adding same-pile resource locks",
        "literature": {
            "source": "Bjarnason, Tadepalli and Fern (2007), Searching Solitaire in Real Time, section 4.1, Figure 8(b), pages 137–138",
            "url": "https://web.engr.oregonstate.edu/~tadepall/papers/solitaire.pdf",
            "scope": "Known secondary resource deadlock; restricted event family counted with exact global pairwise overlaps",
        },
        "rule_scope": "52-card standard tableau; alternating colors; only kings fill empty columns; foundation ascending by suit; arbitrary stock rules; rollback does not defeat the lock",
        "resource_event_count": len(resource_events()),
        "combined_event_count": event_count,
        "combined_pair_count": math.comb(event_count, 2),
        "resource_first_sum": str(first),
        "resource_old_intersection_sum": str(cross),
        "resource_pair_sum": str(pairs),
        "added_loss_lower": float(first - cross - pairs),
        "loss_lower_fraction": str(lower),
        "loss_lower": float(lower),
        "solvability_upper": float(1 - lower),
        "elapsed_seconds": time.perf_counter() - started,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "test_source_sha256": hashlib.sha256(Path(__file__).with_name("test_resource_blockers.py").read_bytes()).hexdigest(),
        "baseline_code_sha256": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in ("blocker_counting.py", "standard_bounds.py")},
        "baseline_sha256": hashlib.sha256(baseline.read_bytes()).hexdigest() if baseline.exists() else None,
    }
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload)
    print(payload, end="")


if __name__ == "__main__":
    main()
