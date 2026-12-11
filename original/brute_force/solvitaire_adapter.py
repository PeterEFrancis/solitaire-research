"""Explicit-deal conversion and independent primitive validation of win traces.

Canonical cards are suit*13+rank_index, with suits C,D,S,H. Tableau cards are
in bottom-to-top deal order, followed by stock cards in draw order. The trace
validator does not import Solvitaire or use its legal-move implementation.
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import subprocess
from typing import Sequence


FOUNDATION_SUITS = (0, 3, 2, 1)  # physical upstream foundation order C,H,S,D


def validate_deal(deal: Sequence[int]) -> None:
    if len(deal) != 52 or set(deal) != set(range(52)):
        raise ValueError("deal must permute 0..51")


def initial_piles(deal: Sequence[int]) -> list[list[int]]:
    validate_deal(deal)
    piles: list[list[int]] = [[], [], [], [], list(reversed([c + 1 for c in deal[28:]])), []]
    cursor = 0
    for size in range(1, 8):
        pile = [-(c + 1) for c in deal[cursor:cursor + size]]
        pile[-1] *= -1
        piles.append(pile)
        cursor += size
    return piles


def deal_to_json(deal: Sequence[int]) -> dict:
    """Solvitaire JSON uses lowercase suit letters for face-down cards."""
    validate_deal(deal)
    def name(card: int, hidden: bool = False) -> str:
        rank = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")[card % 13]
        suit = "CDSH"[card // 13]
        return rank + (suit.lower() if hidden else suit)
    tableau = []
    cursor = 0
    for size in range(1, 8):
        tableau.append([name(deal[cursor + row], row + 1 < size) for row in range(size)])
        cursor += size
    return {"tableau piles": tableau, "stock": [name(card) for card in reversed(deal[28:])]}


def solve(binary: Path, deal: Sequence[int], *, timeout_ms: int = 30_000, trace: bool = True, cache_capacity: int = 1_000_000) -> dict:
    validate_deal(deal)
    request = {"deal": list(deal), "timeout_ms": timeout_ms, "trace": trace, "cache_capacity": cache_capacity}
    result = subprocess.run([str(binary)], input=json.dumps(request) + "\n", text=True, capture_output=True, check=True, timeout=timeout_ms / 1000 + 30)
    return json.loads(result.stdout)


def _rank(card: int) -> int:
    return (abs(card) - 1) % 13 + 1


def _suit(card: int) -> int:
    return (abs(card) - 1) // 13


def _stock_path(stock: list[int], waste: list[int], wanted_stock: list[int], wanted_waste: list[int]) -> list[str]:
    """Find actual draw-three/recycle actions reaching a macro's pre-pop state."""
    stock, waste = list(stock), list(waste)
    seen = set()
    actions = []
    while (tuple(stock), tuple(waste)) not in seen:
        if stock == wanted_stock and waste == wanted_waste:
            return actions
        seen.add((tuple(stock), tuple(waste)))
        if stock:
            for _ in range(min(3, len(stock))):
                waste.append(stock.pop())
            actions.append("draw3")
        elif waste:
            stock, waste = list(reversed(waste)), []
            actions.append("recycle")
        else:
            break
    raise ValueError("stock macro is not reachable by legal draw-three/recycle actions")


def verify_trace(deal: Sequence[int], response: dict) -> dict:
    """Check primitive legality, original hidden cards, conservation and final win.

    Solvitaire K+ stock macros are expanded by searching the finite orbit of
    legal draw-three and recycle actions, rather than trusting their signed
    shortcut count. Other moves are checked directly against ordinary full
    Klondike rules, allowing partial runs and foundation rollback.
    """
    if response.get("status") != "solved":
        raise ValueError("only solved responses can supply a win certificate")
    piles = initial_piles(deal)
    if response.get("initial_piles") != piles:
        raise ValueError("trace initial state does not match the explicit deal")
    original = Counter(range(1, 53))
    actions = Counter()

    def destination_accepts(card: int, destination: int) -> bool:
        if card <= 0:
            return False
        if 0 <= destination < 4:
            return _suit(card) == FOUNDATION_SUITS[destination] and _rank(card) == len(piles[destination]) + 1
        if 6 <= destination < 13:
            target = piles[destination]
            return _rank(card) == 13 if not target else target[-1] > 0 and _rank(target[-1]) == _rank(card) + 1 and _suit(target[-1]) % 2 != _suit(card) % 2
        return False

    for number, move in enumerate(response.get("moves", [])):
        kind = move["type"]
        source, destination, count = move["from"], move["to"], move["count"]
        if not (0 <= source < 13 and 0 <= destination < 13) or source == destination:
            raise ValueError(f"invalid pile refs in move {number}")
        if kind == 2:  # stock_k_plus
            if source != 4 or move["reveal"]:
                raise ValueError("invalid stock move source/reveal")
            expected_stock, expected_waste = list(piles[4]), list(piles[5])
            if count >= 0:
                if count > len(expected_stock):
                    raise ValueError("stock macro count exceeds stock")
                for _ in range(count):
                    expected_waste.append(expected_stock.pop())
            else:
                if -count > len(expected_waste):
                    raise ValueError("negative stock macro count exceeds waste")
                for _ in range(-count):
                    expected_stock.append(expected_waste.pop())
            actions.update(_stock_path(piles[4], piles[5], expected_stock, expected_waste))
            piles[4], piles[5] = expected_stock, expected_waste
            if not piles[5] or not destination_accepts(piles[5][-1], destination):
                raise ValueError("illegal stock card destination")
            piles[destination].append(piles[5].pop())
            if move["flip_waste"]:
                if piles[4]:
                    raise ValueError("cannot recycle a nonempty stock")
                piles[4], piles[5] = list(reversed(piles[5])), []
                actions["recycle"] += 1
            actions["waste_play"] += 1
        elif kind in (0, 1):
            if source == 4 or (kind == 0 and count != 1) or move["flip_waste"]:
                raise ValueError("invalid regular/group move metadata")
            if kind == 1 and not (6 <= source < 13 and 6 <= destination < 13):
                raise ValueError("built groups must move tableau to tableau")
            if count < 1 or count > len(piles[source]):
                raise ValueError("invalid moved group size")
            cards = piles[source][-count:]
            if any(card <= 0 for card in cards):
                raise ValueError("cannot move a face-down card")
            if any(_rank(left) != _rank(right) + 1 or _suit(left) % 2 == _suit(right) % 2 for left, right in zip(cards, cards[1:])):
                raise ValueError("moved cards are not an alternating descending run")
            if not destination_accepts(cards[0], destination):
                raise ValueError("illegal regular/group destination")
            del piles[source][-count:]
            piles[destination].extend(cards)
            revealed = bool(6 <= source < 13 and piles[source] and piles[source][-1] < 0)
            if revealed != move["reveal"]:
                raise ValueError("incorrect tableau reveal flag")
            if revealed:
                piles[source][-1] *= -1
            actions["group" if kind else "single"] += 1
        else:
            raise ValueError("unsupported move type for full Klondike")
        if Counter(abs(card) for pile in piles for card in pile) != original:
            raise ValueError("card conservation failed")
    if piles != response.get("final_piles"):
        raise ValueError("independent final state disagrees with trace")
    if any(len(piles[index]) != 13 for index in range(4)) or any(piles[index] for index in range(4, 13)):
        raise ValueError("trace does not finish with all 52 cards on foundations")
    return {"independently_verified": True, "macro_moves": len(response["moves"]), "primitive_actions": dict(actions)}
