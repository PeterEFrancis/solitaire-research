"""Provisional monotone first-event relaxation including draw-stock order.

E = ever exposed on tableau or ever TOP of waste; T = ever in tableau;
F = ever visited foundation; D = ever departed its ORIGINAL location.
All four facts persist, including after foundation rollback. A winning play
must eventually visit every foundation card, so a closed superset of the
initial facts with F incomplete certifies a loss.

For stock card i (zero-based DRAW-order index), an actual draw can make it
top only if i-d == draw_count-1 modulo draw_count, where d preceding cards
have departed, or if every following stock card has departed (last partial
packet). The optimistic test permits ANY number d up to the number of
possibly departed preceding cards. A waste pop can expose i only after the
next original stock card has departed: any larger gap also includes that
next card. These necessary alternatives are monotone in D. Draws/recycles
are never themselves mistaken for departures. Recycling is allowed only after
the stock is empty, as in the matched rules; early recycling is not covered.

Other implications are necessary first-occurrence dependencies. Persisting
supports, foundation visits, and spaces deliberately relax occupancy and
timing. There is no resource or stage cap. The independent verifier checks
closure of a supplied certificate, without rerunning the least-fixed-point
algorithm. This is research code; do not promote it to a trusted audit oracle
until its proof and independent validation have been completed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class StockClosureCertificate:
    exposed_mask: int
    tableau_mask: int
    foundation_mask: int
    departed_mask: int
    space_possible: bool

    def to_dict(self) -> dict:
        return asdict(self)


class StockAwareClosure:
    def __init__(self, *, ranks: int = 13, heights=(1, 2, 3, 4, 5, 6, 7), draw_count: int = 3):
        if type(ranks) is not int or not 1 <= ranks <= 13 or type(draw_count) is not int or draw_count < 1:
            raise ValueError("ranks1..13 and positive draw count required")
        self.ranks = ranks
        self.cards = 4 * ranks
        self.full = (1 << self.cards) - 1
        self.draw_count = draw_count
        self.heights = tuple(heights)
        if (not self.heights or any(type(x) is not int or x < 0 for x in self.heights)
                or sum(self.heights) > self.cards):
            raise ValueError("nonnegative tableau heights within the deck required")
        self.starts = []
        cursor = 0
        for height in self.heights:
            self.starts.append(cursor)
            cursor += height
        self.stock_start = cursor
        self.parents = tuple(
            sum(1 << (other * ranks + card % ranks + 1) for other in range(4)
                if other % 2 != (card // ranks) % 2)
            if card % ranks < ranks - 1 else 0
            for card in range(self.cards)
        )

    def validate(self, deal) -> None:
        if (len(deal) != self.cards or any(type(c) is not int for c in deal)
                or set(deal) != set(range(self.cards))):
            raise ValueError("deal must permute all canonical cards")

    def analyze(self, deal, *, validate: bool = True) -> StockClosureCertificate:
        if validate:
            self.validate(deal)
        stock = deal[self.stock_start:]
        stock_mask = sum(1 << card for card in stock)
        exposed = tableau = foundation = departed = 0
        space = 0 in self.heights
        for start, height in zip(self.starts, self.heights):
            if height:
                exposed |= 1 << deal[start + height - 1]
        tableau = exposed
        iterations = 0
        while True:
            previous = exposed, tableau, foundation, departed, space
            for card in range(self.cards):
                bit = 1 << card
                if exposed & bit and (card % self.ranks == 0 or foundation & (bit >> 1)):
                    foundation |= bit
                if stock_mask & bit and exposed & bit:
                    if self.parents[card] & tableau or (card % self.ranks == self.ranks - 1 and space):
                        tableau |= bit
            departed |= (foundation | tableau) & stock_mask
            for start, height in zip(self.starts, self.heights):
                for row in range(height - 1, -1, -1):
                    card = deal[start + row]
                    bit = 1 << card
                    if row == height - 1 or departed & (1 << deal[start + row + 1]):
                        exposed |= bit
                        tableau |= bit
                    if (foundation & bit or exposed & bit and (
                            self.parents[card] & tableau or (card % self.ranks == self.ranks - 1 and space))):
                        departed |= bit
                if height and departed & (1 << deal[start]):
                    space = True
            suffix_departed = [False] * len(stock)
            all_after = True
            for index in range(len(stock) - 1, -1, -1):
                suffix_departed[index] = all_after
                all_after = all_after and bool(departed & (1 << stock[index]))
            preceding_departed = 0
            for index, card in enumerate(stock):
                required_removals = (index - self.draw_count + 1) % self.draw_count
                if (required_removals <= preceding_departed or suffix_departed[index]
                        or index + 1 < len(stock) and departed & (1 << stock[index + 1])):
                    exposed |= 1 << card
                preceding_departed += bool(departed & (1 << card))
            iterations += 1
            if previous == (exposed, tableau, foundation, departed, space):
                return StockClosureCertificate(exposed, tableau, foundation, departed, space)
            if iterations > 4 * self.cards + 2:
                raise AssertionError("monotone closure exceeded its finite fact budget")

    def certifies_loss(self, deal, *, validate: bool = True) -> bool:
        return self.analyze(deal, validate=validate).foundation_mask != self.full

    def verify_certificate(self, deal, certificate: StockClosureCertificate) -> bool:
        """Check every implication in sets, independently of the bitset loop."""
        self.validate(deal)
        masks = (certificate.exposed_mask, certificate.tableau_mask,
                 certificate.foundation_mask, certificate.departed_mask)
        if any(type(mask) is not int or mask < 0 or mask & ~self.full for mask in masks):
            return False
        if type(certificate.space_possible) is not bool or certificate.foundation_mask == self.full:
            return False
        exposed, tableau, foundation, departed = (
            {card for card in range(self.cards) if mask & (1 << card)} for mask in masks
        )
        space = certificate.space_possible
        if 0 in self.heights and not space:
            return False
        stock = list(deal[self.stock_start:])
        stock_set = set(stock)

        def can_enter_tableau(card):
            suit, rank = divmod(card, self.ranks)
            if rank == self.ranks - 1:
                return space
            return any(other * self.ranks + rank + 1 in tableau
                       for other in range(4) if other % 2 != suit % 2)

        for card in range(self.cards):
            rank = card % self.ranks
            if card in exposed and (rank == 0 or card - 1 in foundation) and card not in foundation:
                return False
            if card in stock_set:
                if card in exposed and can_enter_tableau(card) and card not in tableau:
                    return False
                if (card in tableau or card in foundation) and card not in departed:
                    return False
            else:
                if card in exposed and card not in tableau:
                    return False
                if (card in foundation or card in exposed and can_enter_tableau(card)) and card not in departed:
                    return False
        for start, height in zip(self.starts, self.heights):
            pile = deal[start:start + height]
            if pile and pile[-1] not in exposed:
                return False
            if pile and pile[0] in departed and not space:
                return False
            for row in range(height - 1):
                if pile[row + 1] in departed and pile[row] not in exposed:
                    return False
        for index, card in enumerate(stock):
            possible_before = sum(c in departed for c in stock[:index])
            draw_possible = any((index - removed + 1) % self.draw_count == 0
                                for removed in range(possible_before + 1))
            last_possible = all(c in departed for c in stock[index + 1:])
            pop_possible = index + 1 < len(stock) and stock[index + 1] in departed
            if (draw_possible or last_possible or pop_possible) and card not in exposed:
                return False
        return True
