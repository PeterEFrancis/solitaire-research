"""A sound, incomplete deadlock test based on optimistic card accessibility.

This is a *loss certificate*, not a winnability solver.  Failure to find a
deadlock says nothing about whether a deal can be won.

Relaxation and proof
--------------------
Let E be the cards that the relaxation has exposed.  Initially E contains every
stock card and the initially face-up top of every tableau pile.  Stock order,
draw count and recycle limits have therefore all been relaxed.  Exposed cards
remain in E forever and may be reused as supports, even after the relaxation
has removed them.  Occupancy, competing uses of supports and empty-column
availability are ignored.

In the basic relaxation, the current frontier card c of an original tableau
pile may be removed if:

* c is a King; or
* every lower rank of c's suit belongs to E; or
* some opposite-colour card one rank above c belongs to E.

Removal exposes the next original card below c.  Iterate to the least fixed
point.  Any card outside E at that fixed point can never be exposed in an
actual legal play.  Hence a nonempty complement certifies an unwinnable deal.

To prove this, induct on first exposures in an actual play.  All initial first
exposures are in E.  Before an initially hidden card h is first exposed, its
original immediate cover c must leave that original pile.  At c's first such
departure, the original card h is still face down.  Thus c must be the critical
(bottom) card of a moved built group, or move alone to foundation.  It cannot
depart as a follower of h.  A tableau move needs an already exposed support
unless c is a King; a foundation move needs every lower same-suit rank already
exposed.  All these prerequisites belong to E by induction.  The relaxation
can therefore remove c and expose h.  This argument still holds when partial
built groups and foundation-to-tableau rollback are allowed.

The procedure depends only on the ordered tableau.  Each positive certificate
therefore covers every permutation of the remaining stock cards, under any
draw count or recycle limit with ordinary alternating-colour Klondike moves.

Two optional, sound refinements are enabled by default.  Stock cards are
accessible for foundation purposes, but may become tableau supports only after
they can themselves build on a reachable support (or enter an empty space as
a King).  An empty space is considered possible only after some original
pile's bottom card can be removed; once possible it is reusable forever.
Both refinements preserve the same first-occurrence induction: a stock card's
first entry into the tableau needs a previously reachable support or space,
and the first empty space needs an original bottom card's departure.

These are optimistic reachability/deadlock relaxations, a research approach
used in prior solitaire work; no novelty claim is made by this implementation.
Relevant prior work includes Bjarnason, Tadepalli and Fern (2007), section 4.1,
https://web.engr.oregonstate.edu/~tadepall/papers/solitaire.pdf ; de Ruiter
(2012), https://theses.liacs.nl/pdf/2012-09JohandeRuiter.pdf ; and Waller
(2023), https://jack.waller.systems/Dissertation.pdf .  Their precise stock
rules and abstractions differ; this module does not claim to reproduce all
their reported experiments.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import random
import time
from typing import Sequence

from solitaire.game import DeckConfig


@dataclass(frozen=True)
class ClosureResult:
    """Fixed point together with a small independently checkable certificate."""

    exposed_mask: int
    hidden_cards: tuple[int, ...]
    frontier_cards: tuple[int, ...]
    space_possible: bool = True

    @property
    def certifies_loss(self) -> bool:
        return bool(self.hidden_cards)


class DeadlockClosure:
    """Reuse card masks and tableau geometry across many deals."""

    def __init__(
        self,
        config: DeckConfig | None = None,
        *,
        free_stock_supports: bool = False,
        free_king_spaces: bool = False,
    ) -> None:
        self.config = config or DeckConfig()
        self.free_stock_supports = free_stock_supports
        self.free_king_spaces = free_king_spaces
        self.deck_size = self.config.deck_size
        self.full_mask = (1 << self.deck_size) - 1
        self.lower_masks: list[int] = []
        self.support_masks: list[int] = []
        self.kings_mask = 0
        self.child_masks: list[int] = []
        for card in range(self.deck_size):
            suit, rank = divmod(card, self.config.n)
            self.lower_masks.append(((1 << rank) - 1) << (suit * self.config.n))
            supports = 0
            if rank + 1 == self.config.n:
                self.kings_mask |= 1 << card
            else:
                for other_suit in range(self.config.suits):
                    if other_suit % 2 != suit % 2:
                        supports |= 1 << (other_suit * self.config.n + rank + 1)
            self.support_masks.append(supports)
            self.child_masks.append(
                sum(
                    1 << (other_suit * self.config.n + rank - 1)
                    for other_suit in range(self.config.suits)
                    if other_suit % 2 != suit % 2
                )
                if rank else 0
            )

        starts = []
        ends = []
        cursor = 0
        for column in range(self.config.resolved_tableau_columns()):
            end = min(cursor + column + 1, self.deck_size)
            if end > cursor:
                starts.append(cursor)
                ends.append(end - 1)
            cursor = end
        self.starts = tuple(starts)
        self.ends = tuple(ends)
        self.tableau_cards = cursor
        self.initial_space = len(starts) < self.config.resolved_tableau_columns()
        self.initial_hidden_positions = tuple(
            position
            for start, end in zip(self.starts, self.ends)
            for position in range(start, end)
        )

    def _validate(self, deal: Sequence[int]) -> None:
        if len(deal) != self.deck_size or set(deal) != set(range(self.deck_size)):
            raise ValueError("deal must be a permutation of every card id")

    def _propagate_stock_supports(self, supports: int, stock: int, pending: int) -> int:
        while pending:
            bit = pending & -pending
            pending ^= bit
            new = self.child_masks[bit.bit_length() - 1] & stock & ~supports
            supports |= new
            pending |= new
        return supports

    def _fixed_point(self, deal: Sequence[int]) -> tuple[int, list[int], bool]:
        # The initial complement is exactly the original face-down tableau.
        exposed = self.full_mask
        for position in self.initial_hidden_positions:
            exposed ^= 1 << deal[position]
        pointers = list(self.ends)
        stock = sum(1 << card for card in deal[self.tableau_cards:])
        space = self.initial_space or self.free_king_spaces
        if self.free_stock_supports:
            supports = exposed
        else:
            supports = exposed & ~stock
            if space:
                supports |= self.kings_mask & stock
            supports = self._propagate_stock_supports(supports, stock, supports)
        lower_masks = self.lower_masks
        support_masks = self.support_masks
        starts = self.starts
        kings_mask = self.kings_mask
        changed = True
        while changed:
            changed = False
            for column, start in enumerate(starts):
                pointer = pointers[column]
                while pointer >= start:
                    card = deal[pointer]
                    lower = lower_masks[card]
                    if not (
                        (space and kings_mask & (1 << card))
                        or (lower & exposed) == lower
                        or (support_masks[card] & supports)
                    ):
                        break
                    pointer -= 1
                    changed = True
                    if pointer < start:
                        if not space:
                            space = True
                            if not self.free_stock_supports:
                                pending = kings_mask & stock & ~supports
                                supports |= pending
                                supports = self._propagate_stock_supports(supports, stock, pending)
                    else:
                        new = 1 << deal[pointer]
                        exposed |= new
                        supports |= new
                        if not self.free_stock_supports:
                            supports = self._propagate_stock_supports(supports, stock, new)
                pointers[column] = pointer
            if exposed == self.full_mask:
                break
        return exposed, pointers, space

    def certifies_loss(self, deal: Sequence[int], *, validate: bool = True) -> bool:
        if validate:
            self._validate(deal)
        exposed, _, _ = self._fixed_point(deal)
        return exposed != self.full_mask

    def analyze(self, deal: Sequence[int], *, validate: bool = True) -> ClosureResult:
        if validate:
            self._validate(deal)
        exposed, pointers, space = self._fixed_point(deal)
        hidden = tuple(
            card for card in range(self.deck_size) if not exposed & (1 << card)
        )
        frontier = tuple(
            deal[pointer]
            for pointer, start in zip(pointers, self.starts)
            if pointer > start
        )
        return ClosureResult(exposed, hidden, frontier, space)

    def has_static_blocker(self, deal: Sequence[int], *, validate: bool = True) -> bool:
        """The earlier one-pile lower-suit plus all-supports certificate."""
        if validate:
            self._validate(deal)
        for start, end in zip(self.starts, self.ends):
            below = 0
            for position in range(start, end + 1):
                card = deal[position]
                supports = self.support_masks[card]
                if (
                    supports
                    and (self.lower_masks[card] & below)
                    and (supports & below) == supports
                ):
                    return True
                below |= 1 << card
        return False

    def verify_certificate(
        self,
        deal: Sequence[int],
        hidden_cards: Sequence[int] | ClosureResult,
    ) -> bool:
        """Check an arbitrary proposed never-exposed set without running closure.

        The complement must contain all stock cards and initial tableau tops.
        For every pile, its first proposed hidden card from the top must have
        an exposed cover that cannot depart using any card in the complement.
        The earliest actual exposure of a proposed hidden card is impossible.
        """
        self._validate(deal)
        if isinstance(hidden_cards, ClosureResult):
            space = hidden_cards.space_possible
            hidden = set(hidden_cards.hidden_cards)
        else:
            # A bare hidden set proposes the more optimistic, always available
            # empty-space certificate.  Pass the full result for space locks.
            space = True
            hidden = set(hidden_cards)
        if not hidden or not hidden <= set(range(self.deck_size)):
            return False
        if hidden & set(deal[self.tableau_cards:]):
            return False
        hidden_mask = sum(1 << card for card in hidden)
        outside = self.full_mask ^ hidden_mask
        stock = sum(1 << card for card in deal[self.tableau_cards:])
        if (self.initial_space or self.free_king_spaces) and not space:
            return False
        if self.free_stock_supports:
            supports = outside
        else:
            supports = outside & ~stock
            if space:
                supports |= self.kings_mask & stock
            supports = self._propagate_stock_supports(supports, stock, supports)

        def can_depart(card: int) -> bool:
            lower = self.lower_masks[card]
            return bool(
                (space and self.kings_mask & (1 << card))
                or (lower & outside) == lower
                or self.support_masks[card] & supports
            )

        for start, end in zip(self.starts, self.ends):
            if deal[end] in hidden:
                return False
            for position in range(end - 1, start - 1, -1):
                if deal[position] in hidden:
                    cover = deal[position + 1]
                    if can_depart(cover):
                        return False
                    break
            else:
                # If this fully exposed original pile could be cleared, a
                # proposed no-space invariant would not be closed.
                if not space and can_depart(deal[start]):
                    return False
        return True


def benchmark(
    games: int,
    seed: int,
    config: DeckConfig,
    *,
    free_stock_supports: bool = False,
    free_king_spaces: bool = False,
) -> dict[str, object]:
    """Uniform pseudorandom shuffles; counts are empirical, not exact weights."""
    if games < 1:
        raise ValueError("games must be positive")
    classifier = DeadlockClosure(
        config,
        free_stock_supports=free_stock_supports,
        free_king_spaces=free_king_spaces,
    )
    rng = random.Random(seed)
    deal = list(range(config.deck_size))
    losses = static = additional = 0
    witness = None
    start = time.perf_counter()
    for _ in range(games):
        rng.shuffle(deal)
        closure_loss = classifier.certifies_loss(deal, validate=False)
        static_loss = classifier.has_static_blocker(deal, validate=False)
        if static_loss and not closure_loss:
            raise AssertionError("closure failed to detect a static blocker")
        losses += closure_loss
        static += static_loss
        if closure_loss and not static_loss:
            additional += 1
            if witness is None:
                result = classifier.analyze(deal, validate=False)
                if not classifier.verify_certificate(deal, result):
                    raise AssertionError("invalid closure certificate")
                witness = {
                    "deal": list(deal),
                    "hidden_cards": list(result.hidden_cards),
                    "frontier_cards": list(result.frontier_cards),
                    "space_possible": result.space_possible,
                }
    elapsed = time.perf_counter() - start
    return {
        "method": "optimistic-accessibility-closure-v2",
        "free_stock_supports": free_stock_supports,
        "free_king_spaces": free_king_spaces,
        "n": config.n,
        "k": config.k,
        "t": config.resolved_tableau_columns(),
        "games": games,
        "seed": seed,
        "shuffle": "Python random.Random.shuffle, repeated shuffles of one list",
        "closure_certified_losses": losses,
        "static_certified_losses": static,
        "additional_certified_losses": additional,
        "closure_loss_rate": losses / games,
        "static_loss_rate": static / games,
        "elapsed_seconds": elapsed,
        "deals_per_second_including_shuffle_and_both_tests": games / elapsed,
        "additional_loss_witness": witness,
        "interpretation": "Empirical certificate coverage; not an exact winnability rate.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=1_000_000)
    parser.add_argument("--seed", type=int, default=2026112001)
    parser.add_argument("--n", type=int, default=13)
    parser.add_argument("--k", type=int, default=2)
    parser.add_argument("--t", type=int)
    parser.add_argument("--free-stock-supports", action="store_true")
    parser.add_argument("--free-king-spaces", action="store_true")
    args = parser.parse_args()
    print(json.dumps(benchmark(
        args.games, args.seed, DeckConfig(args.n, args.k, args.t),
        free_stock_supports=args.free_stock_supports,
        free_king_spaces=args.free_king_spaces,
    ), indent=2))


if __name__ == "__main__":
    main()
