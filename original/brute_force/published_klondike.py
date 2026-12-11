"""Published Blake--Gent deals, exact seed mapping, and matched Wilson bounds.

The archived outcomes are CC0 data from Figshare version 5. A published seed
is not interchangeable with a Python random seed or another solver's default
shuffle. This module independently implements the C++ std::mt19937 seeding,
Boost uniform_int bucket/rejection rule, and Solvitaire's diagonal dealing.

Canonical cards are 13*suit+rank_index, suits C,D,S,H and ranks A=0..K=12.
A canonical deal lists each tableau bottom-to-top, followed by stock DRAW order.
Counting supplied outcomes does not validate them: callers must separately
verify winning traces or justify complete unsolvability certificates.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
DATA = HERE / "results" / "published-klondike-v5"
METADATA = HERE / "results" / "published-klondike-v5-status.json"
SUITS = "CDSH"
BG_TO_CANONICAL_SUIT = (0, 3, 2, 1)  # upstream C,H,S,D -> canonical C,D,S,H
REFERENCE_SEEDS = (0, 1, 2, 7, 42, 7285, 27587, 36992, 999999, 1000000, 2147483647)


class MT19937:
    """The standard 32-bit engine with C++ single-integer seed initialization."""

    def __init__(self, seed: int):
        if type(seed) is not int or not 0 <= seed <= 0xffffffff:
            raise ValueError("seed must be an unsigned 32-bit integer")
        state = [seed]
        for i in range(1, 624):
            previous = state[-1]
            state.append((1812433253 * (previous ^ (previous >> 30)) + i) & 0xffffffff)
        self.state = state
        self.index = 624

    def next_u32(self) -> int:
        if self.index == 624:
            for i in range(624):
                combined = (self.state[i] & 0x80000000) | (self.state[(i + 1) % 624] & 0x7fffffff)
                self.state[i] = self.state[(i + 397) % 624] ^ (combined >> 1) ^ (0x9908b0df if combined & 1 else 0)
            self.index = 0
        value = self.state[self.index]
        self.index += 1
        value ^= value >> 11
        value ^= (value << 7) & 0x9d2c5680
        value ^= (value << 15) & 0xefc60000
        value ^= value >> 18
        return value & 0xffffffff


def boost_uniform(engine: MT19937, bound: int) -> int:
    """Boost's uniform integer rule for [0,bound), with full-u32 engine range."""
    if type(bound) is not int or not 1 <= bound <= 0x100000000:
        raise ValueError("bound must be in 1..2^32")
    bucket = 0x100000000 // bound
    while True:
        result = engine.next_u32() // bucket
        if result < bound:
            return result


def deal_shuffled_cards(shuffled: list[int] | tuple[int, ...]) -> tuple[int, ...]:
    """Apply upstream stock-first, reverse-column diagonal dealing."""
    if len(shuffled) != 52 or set(shuffled) != set(range(52)):
        raise ValueError("expected every canonical card exactly once")
    tableau = [[] for _ in range(7)]
    cursor = 27
    for row in range(7):
        for column in range(6, row - 1, -1):
            tableau[column].append(shuffled[cursor])
            cursor -= 1
    return tuple(card for pile in tableau for card in pile) + tuple(shuffled[28:])


def solvitaire_deal(seed: int) -> tuple[int, ...]:
    """Reproduce the full 52-card published Solvitaire deal for this seed."""
    engine = MT19937(seed)
    cards = [13 * BG_TO_CANONICAL_SUIT[suit] + rank for rank in range(13) for suit in range(4)]
    for index in range(51, 0, -1):
        other = boost_uniform(engine, index + 1)
        cards[index], cards[other] = cards[other], cards[index]
    return deal_shuffled_cards(cards)


def card_name(card: int) -> str:
    if type(card) is not int or not 0 <= card < 52:
        raise ValueError("invalid canonical card")
    rank = card % 13
    return ("A" if rank == 0 else "J" if rank == 10 else "Q" if rank == 11 else "K" if rank == 12 else str(rank + 1)) + SUITS[card // 13]


@dataclass(frozen=True)
class OutcomeCounts:
    wins: int
    losses: int
    unknown: int

    def __post_init__(self):
        if any(type(value) is not int or value < 0 for value in (self.wins, self.losses, self.unknown)):
            raise ValueError("nonnegative integer counts required")
        if self.total == 0:
            raise ValueError("empty sample")

    @property
    def total(self) -> int:
        return self.wins + self.losses + self.unknown


BG_COUNTS = OutcomeCounts(819371, 180472, 157)
CP2025_COUNTS = OutcomeCounts(819382, 180535, 83)


def wilson_interval(successes: int, total: int, confidence: float = .95) -> tuple[float, float]:
    if type(successes) is not int or type(total) is not int or not 0 <= successes <= total or total < 1:
        raise ValueError("invalid binomial counts")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between zero and one")
    z = NormalDist().inv_cdf((1 + confidence) / 2)
    probability = successes / total
    denominator = 1 + z * z / total
    center = (probability + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(probability * (1 - probability) / total + z * z / (4 * total * total)) / denominator
    return max(0., center - radius), min(1., center + radius)


def conservative_interval(counts: OutcomeCounts, confidence: float = .95) -> dict:
    """Wilson lower endpoint treating unresolved deals as losses, upper as wins."""
    lower = wilson_interval(counts.wins, counts.total, confidence)[0]
    upper = wilson_interval(counts.wins + counts.unknown, counts.total, confidence)[1]
    return {
        "confidence": confidence,
        "lower": lower,
        "upper": upper,
        "midpoint": (lower + upper) / 2,
        "half_width": (upper - lower) / 2,
        "method": "conservative envelope of Wilson intervals over all unresolved assignments",
    }


def load_status_sets() -> dict[str, frozenset[int]]:
    """Validate the official compressed data and full one-million-seed partition."""
    metadata = json.loads(METADATA.read_text())
    result = {}
    for status in ("solved", "unsolvable", "unknown"):
        name = f"klondike.all-{status}.txt.gz"
        content = (DATA / name).read_bytes()
        record = metadata["files"][name]
        if hashlib.sha256(content).hexdigest() != record["sha256"]:
            raise ValueError(f"published data hash mismatch: {name}")
        seeds = tuple(map(int, gzip.decompress(content).split()))
        if len(seeds) != len(set(seeds)) or len(seeds) != record["count"]:
            raise ValueError(f"published data count/duplicate mismatch: {name}")
        result[status] = frozenset(seeds)
    if any(result[left] & result[right] for left, right in (("solved", "unsolvable"), ("solved", "unknown"), ("unsolvable", "unknown"))):
        raise ValueError("published outcome sets overlap")
    if set.union(*(set(value) for value in result.values())) != set(range(1, 1000001)):
        raise ValueError("published sample differs from seeds 1..1000000")
    return result


def unknown_seeds() -> tuple[int, ...]:
    content = (DATA / "klondike.all-unknown.txt.gz").read_bytes()
    metadata = json.loads(METADATA.read_text())
    if hashlib.sha256(content).hexdigest() != metadata["files"]["klondike.all-unknown.txt.gz"]["sha256"]:
        raise ValueError("published unknown data hash mismatch")
    result = tuple(map(int, gzip.decompress(content).split()))
    if len(result) != 157 or len(set(result)) != 157:
        raise ValueError("expected 157 distinct published unknown seeds")
    return result


def reclassified_counts(outcomes: Mapping[int, str]) -> OutcomeCounts:
    """Update the BG sample using supplied classifications of its unknowns."""
    allowed = set(unknown_seeds())
    if any(type(seed) is not int or seed not in allowed for seed in outcomes):
        raise ValueError("only published unknown seeds can be reclassified")
    if any(value not in ("win", "loss") for value in outcomes.values()):
        raise ValueError("a resolved outcome must be win or loss")
    wins = sum(value == "win" for value in outcomes.values())
    losses = len(outcomes) - wins
    return OutcomeCounts(BG_COUNTS.wins + wins, BG_COUNTS.losses + losses, BG_COUNTS.unknown - len(outcomes))


def _input_json(deal: tuple[int, ...]) -> dict:
    tableau = []
    cursor = 0
    for size in range(1, 8):
        pile = []
        for row in range(size):
            name = card_name(deal[cursor])
            cursor += 1
            if row + 1 < size:
                name = name[:-1] + name[-1].lower()
            pile.append(name)
        tableau.append(pile)
    return {"tableau piles": tableau, "stock": [card_name(card) for card in reversed(deal[28:])]}


def audit_seed_mapping(bridge: Path, cli: Path, checkout: Path) -> dict:
    """Compare all positions with upstream C++, then import explicit layouts.

    The bridge only exposes upstream state. It supplies no shuffle or dealing
    implementation. The unmodified CLI additionally imports eleven explicit
    JSON deals and must print the same initial board as its native seed path.
    CLI --deal-only cannot be used for that import check: upstream ignores
    input files in that mode and constructs a random-seeded game instead.
    """
    seeds = tuple(dict.fromkeys(REFERENCE_SEEDS + unknown_seeds()))

    def query(requests):
        text = "".join(json.dumps(request) + "\n" for request in requests)
        result = subprocess.run([str(bridge)], input=text, text=True, capture_output=True, check=True, timeout=60)
        return [json.loads(line) for line in result.stdout.splitlines()]

    upstream = query({"seed": seed, "id": seed, "deal_only": True} for seed in seeds)
    imported = query({"id": seed, "deal": solvitaire_deal(seed), "deal_only": True} for seed in seeds)
    if len(upstream) != len(seeds) or len(imported) != len(seeds):
        raise AssertionError("upstream export count mismatch")
    records = []
    for seed, original, roundtrip in zip(seeds, upstream, imported):
        deal = solvitaire_deal(seed)
        if original.get("id") != seed or original.get("seed") != seed or tuple(original.get("canonical_deal", ())) != deal:
            raise AssertionError(f"upstream seed deal mismatch: {seed}")
        if roundtrip.get("id") != seed or tuple(roundtrip.get("canonical_deal", ())) != deal or roundtrip.get("initial_piles") != original.get("initial_piles"):
            raise AssertionError(f"upstream explicit deal import mismatch: {seed}")
        records.append({"seed": seed, "canonical_deal": deal, "upstream_initial_piles": original["initial_piles"]})
    cli_records = []
    with tempfile.TemporaryDirectory(prefix="published-klondike-import-") as folder:
        for seed in REFERENCE_SEEDS:
            path = Path(folder) / f"seed-{seed}.json"
            path.write_text(json.dumps(_input_json(solvitaire_deal(seed))))
            base = [str(cli), "--type", "klondike", "--timeout", "1", "--streamliners", "none"]
            native = subprocess.run(base + ["--random", str(seed)], text=True, capture_output=True, check=True, timeout=10)
            explicit = subprocess.run(base + [str(path)], text=True, capture_output=True, check=True, timeout=10)

            def initial(text):
                return text.split("Deal:\n", 1)[1].split("===================================", 1)[0]

            if initial(native.stdout) != initial(explicit.stdout):
                raise AssertionError(f"unmodified CLI initial deal mismatch: {seed}")
            cli_records.append({"seed": seed, "initial_board_sha256": hashlib.sha256(initial(native.stdout).encode()).hexdigest(), "matched": True})
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    sources = [
        checkout / "src/main/game/search-state/game_state.cpp",
        checkout / "src/main/game/card.cpp",
        checkout / "src/main/input-output/input/json-parsing/deal_parser.cpp",
        checkout / "src/main/input-output/input/sol_preset_types.cpp",
    ]
    return {
        "status": "all positions and explicit import paths agree",
        "reference_seeds": REFERENCE_SEEDS,
        "published_unknown_seed_count": 157,
        "distinct_seeds_checked": len(seeds),
        "canonical_positions_compared": 52 * len(seeds),
        "full_hidden_card_and_stock_import_roundtrips": len(seeds),
        "unmodified_cli_import_checks": cli_records,
        "records": records,
        "provenance": {
            "upstream_url": "https://github.com/thecharlieblake/Solvitaire",
            "upstream_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip(),
            "bridge_binary_sha256": digest(bridge),
            "cli_binary_sha256": digest(cli),
            "adapter_sha256": digest(Path(__file__)),
            "bridge_source_sha256": digest(HERE / "solvitaire_bridge.cpp"),
            "upstream_source_sha256": {str(path.relative_to(checkout)): digest(path) for path in sources},
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-seed-mapping", action="store_true")
    parser.add_argument("--bridge", type=Path)
    parser.add_argument("--solvitaire", type=Path)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.audit_seed_mapping:
        if any(path is None for path in (args.bridge, args.solvitaire, args.checkout)):
            parser.error("the mapping audit requires --bridge, --solvitaire and --checkout")
        result = audit_seed_mapping(args.bridge, args.solvitaire, args.checkout)
    else:
        result = {
            "published_counts": BG_COUNTS.__dict__,
            "published_interval": conservative_interval(BG_COUNTS),
            "cp2025_counts": CP2025_COUNTS.__dict__,
            "cp2025_interval": conservative_interval(CP2025_COUNTS),
            "unknown_seeds": unknown_seeds(),
        }
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(payload)
    else:
        print(payload, end="")
