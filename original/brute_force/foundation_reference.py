"""Positive, independent reference counting for de Ruiter's braid numbers.

This follows the forbidden-matching method in section 5.4 of Johan de
Ruiter's 2012 thesis, rather than using the alternating trace generating
function in ``foundation_counting``.  A row records its remaining height
and which currently available destination slots its top card cannot fill.

At each state, branch on the first available pair: match it now, then forbid
that pair while considering later branches.  Consuming a source card resets
its restrictions; consuming a destination slot clears that destination's
restriction from every source card.  Thus equivalent move orders are counted
once while every compatible final assignment remains represented.

Both a memo-state cap and a process-memory guard bound reference experiments.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from functools import cache
from itertools import permutations
import json
import math
from pathlib import Path
import resource
import sys
import time
from typing import Callable


class ReferenceLimitExceeded(RuntimeError):
    """The configured resource guard stopped an unfinished count."""


@dataclass
class ReferenceStats:
    states_started: int = 0
    cache_hits: int = 0
    cached_states: int = 0
    maximum_rss_bytes: int = 0
    elapsed_seconds: float = 0.0


def _rss_bytes() -> int:
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform == "darwin" else value * 1024)


@cache
def _mask_map(order: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(
        sum(1 << new for new, old in enumerate(order) if mask & (1 << old))
        for mask in range(1 << len(order))
    )


@cache
def _destination_maps(destination: tuple[int, ...]) -> tuple[tuple[int, ...], ...]:
    ordered = tuple(sorted(destination))
    # Empty columns have no remaining slot and carry no restrictions; keeping
    # their relative order avoids equivalent permutations of these zeros.
    zeros = tuple(index for index, height in enumerate(destination) if not height)
    active = tuple(index for index, height in enumerate(destination) if height)
    return tuple(
        _mask_map(zeros + order)
        for order in permutations(active)
        if tuple(destination[index] for index in zeros + order) == ordered
    )


class PositiveBraidCounter:
    """Count labeled-pile configurations with a positive matching recursion.

    Source rows are packed as ``height << destinations | forbidden_mask``.
    Sorting these rows identifies bijective residual counting problems; all
    labeled rows are still enumerated when constructing the branches.
    Destination columns keep their original order unless the optional
    permutation normalization also remaps every forbidden-mask bit.
    """

    def __init__(
        self,
        *,
        max_states: int = 2_000_000,
        max_memory_mb: float = 512,
        progress: Callable[[ReferenceStats], None] | None = None,
        progress_interval: int = 100_000,
        canonical_destinations: bool = False,
    ):
        if max_states < 1 or max_memory_mb <= 0 or progress_interval < 1:
            raise ValueError("resource limits and progress interval must be positive")
        self.max_states = max_states
        self.max_memory_bytes = int(max_memory_mb * 1024 * 1024)
        self.progress = progress
        self.progress_interval = progress_interval
        self.canonical_destinations = canonical_destinations
        self.stats = ReferenceStats()
        self.memo: dict[tuple[tuple[int, ...], tuple[int, ...]], int] = {}
        self.columns = 0
        self.started = 0.0

    def _check_limits(self, *, force: bool = False) -> None:
        if self.stats.states_started >= self.max_states:
            raise ReferenceLimitExceeded(f"state cap reached: {self.max_states:,}")
        if force or self.stats.states_started % 1024 == 0:
            self.stats.maximum_rss_bytes = max(self.stats.maximum_rss_bytes, _rss_bytes())
            if self.stats.maximum_rss_bytes >= self.max_memory_bytes:
                raise ReferenceLimitExceeded(
                    f"process memory guard reached: {self.stats.maximum_rss_bytes / 1024**2:.1f} MiB"
                )

    def _update_stats(self) -> None:
        self.stats.cached_states = len(self.memo)
        self.stats.maximum_rss_bytes = max(self.stats.maximum_rss_bytes, _rss_bytes())
        self.stats.elapsed_seconds = time.perf_counter() - self.started

    def count(self, source: tuple[int, ...], destination: tuple[int, ...]) -> int:
        if any(height < 0 for height in source + destination):
            raise ValueError("pile heights must be nonnegative")
        source = tuple(height for height in source if height)
        destination = tuple(height for height in destination if height)
        self.memo.clear()
        self.stats = ReferenceStats()
        self.columns = len(destination)
        if self.canonical_destinations and self.columns > 6:
            raise ValueError("destination permutation normalization is limited to six columns")
        self.started = time.perf_counter()
        try:
            self._check_limits(force=True)
            if sum(source) != sum(destination):
                return 0
            rows = tuple(sorted(height << self.columns for height in source))
            return self._count(rows, destination)
        finally:
            self._update_stats()

    def _count(self, rows: tuple[int, ...], destination: tuple[int, ...]) -> int:
        if self.canonical_destinations:
            mask_limit = (1 << self.columns) - 1
            if any(row & mask_limit for row in rows):
                rows = min(
                    tuple(sorted((row & ~mask_limit) | mapping[row & mask_limit] for row in rows))
                    for mapping in _destination_maps(destination)
                )
            destination = tuple(sorted(destination))
        key = rows, destination
        known = self.memo.get(key)
        if known is not None:
            self.stats.cache_hits += 1
            return known
        self._check_limits()
        self.stats.states_started += 1
        if self.progress is not None and self.stats.states_started % self.progress_interval == 0:
            self._update_stats()
            self.progress(self.stats)
        if not rows:
            result = 1
        else:
            # If only one destination remains, choose its first card, after
            # which all restrictions on that destination disappear.  The
            # remainder is an ordinary interleaving of fixed source chains.
            active_destinations = tuple(index for index, height in enumerate(destination) if height)
            if len(active_destinations) == 1:
                bit = 1 << active_destinations[0]
                heights = tuple(row >> self.columns for row in rows)
                denominator = math.prod(math.factorial(height) for height in heights)
                result = sum(
                    math.factorial(sum(heights) - 1) * height // denominator
                    for row, height in zip(rows, heights)
                    if not row & bit
                )
            else:
                result = 0
                current = list(rows)
                for index in range(len(current)):
                    for column in active_destinations:
                        bit = 1 << column
                        if current[index] & bit:
                            continue
                        next_destination = list(destination)
                        next_destination[column] -= 1
                        child = [row & ~bit for row in current]
                        height = (current[index] >> self.columns) - 1
                        if height:
                            child[index] = height << self.columns
                        else:
                            del child[index]
                        result += self._count(tuple(sorted(child)), tuple(next_destination))
                        # Later branches exclude this exact current card/slot
                        # pair, until one of its endpoints has been consumed.
                        current[index] |= bit
        self.memo[key] = result
        return result


def _partitions(total: int, minimum: int = 1):
    if total == 0:
        yield ()
    for first in range(minimum, total + 1):
        for tail in _partitions(total - first, first):
            yield (first,) + tail


def verify_small(maximum_size: int = 6) -> dict:
    """Compare the two independently constructed recurrences and known terms."""
    from .foundation_counting import braid_count

    comparisons = 0
    published = (2, 16, 128, 1156, 10952, 107584)
    for symmetry in (False, True):
        counter = PositiveBraidCounter(
            max_states=200_000, max_memory_mb=256, canonical_destinations=symmetry,
        )
        for size in range(maximum_size + 1):
            shapes = tuple(_partitions(size))
            for source in shapes:
                for destination in shapes:
                    observed = counter.count(source, destination)
                    expected = braid_count(source, destination)
                    if observed != expected:
                        raise AssertionError((symmetry, source, destination, observed, expected))
                    comparisons += 1
        for height, expected in enumerate(published, 1):
            observed = counter.count((height, height), (height, height))
            if observed != expected:
                raise AssertionError((symmetry, height, observed, expected))
    limited = PositiveBraidCounter(max_states=1, max_memory_mb=256)
    try:
        limited.count((2, 2), (2, 2))
    except ReferenceLimitExceeded:
        pass
    else:
        raise AssertionError("state limit did not stop the reference count")
    return {
        "comparisons": comparisons, "maximum_size": maximum_size,
        "published_terms": list(published), "destination_symmetry_modes": 2,
        "state_guard_verified": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="2,3,4,5,6,7")
    parser.add_argument("--destination", default="6,7,7,7")
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--max-memory-mb", type=float, default=512)
    parser.add_argument("--progress-interval", type=int, default=100_000)
    parser.add_argument("--canonical-destinations", action="store_true")
    parser.add_argument("--verify-small", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.verify_small:
        print(json.dumps(verify_small(), indent=2))
        return
    source = tuple(int(value) for value in args.source.split(",") if value)
    destination = tuple(int(value) for value in args.destination.split(",") if value)
    def progress(stats: ReferenceStats) -> None:
        print(
            f"states {stats.states_started:,}; cached {stats.cached_states:,}; "
            f"rss {stats.maximum_rss_bytes / 1024**2:.1f} MiB; {stats.elapsed_seconds:.1f}s",
            file=sys.stderr, flush=True,
        )
    counter = PositiveBraidCounter(
        max_states=args.max_states,
        max_memory_mb=args.max_memory_mb,
        progress=progress,
        progress_interval=args.progress_interval,
        canonical_destinations=args.canonical_destinations,
    )
    result = {
        "method": "positive forbidden matching", "source": source,
        "destination": destination, "destination_symmetry": args.canonical_destinations,
    }
    try:
        result["count"] = str(counter.count(source, destination))
        result["status"] = "complete"
    except ReferenceLimitExceeded as error:
        result["status"] = "resource_limit"
        result["reason"] = str(error)
    result["stats"] = asdict(counter.stats)
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
