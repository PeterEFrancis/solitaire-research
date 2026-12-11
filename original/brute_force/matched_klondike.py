"""Independent primitive-move checker for the Blake--Gent Klondike rules.

Cards use ``13 * suit + rank_index``, suits C,D,S,H and ranks A=0,...,K=12.
A deal lists each tableau pile bottom-to-top, then stock cards in draw order.
Move triples are (source, destination, card): 0=waste, 1..4=foundations,
5..11=tableau. (0,0,0) draws three, or recycles the exhausted stock once.

This module neither imports nor reproduces a solver's compressed state or
pruning rules. It checks actual stock/waste lists and face-down exposure.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
import hashlib


SUITS = "CDSH"
FULL_DECK = frozenset(range(52))


class InvalidMove(ValueError):
    pass


def _integer(value, minimum: int, maximum: int, name: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise InvalidMove(f"invalid {name}: {value!r}")
    return value


def decode_move(move) -> tuple[int, int, int]:
    if isinstance(move, Mapping):
        if move.get("kind") == "draw":
            return 0, 0, 0
        if move.get("kind") != "move":
            raise InvalidMove("unknown move kind")

        def position(kind: str, index) -> int:
            if kind == "waste":
                if index is not None:
                    raise InvalidMove("waste has no index")
                return 0
            if kind == "foundation":
                return 1 + _integer(index, 0, 3, "foundation index")
            if kind == "tableau":
                return 5 + _integer(index, 0, 6, "tableau index")
            raise InvalidMove("unknown position kind")

        source = position(move.get("source"), move.get("source_index"))
        destination = position(move.get("destination"), move.get("destination_index"))
        return source, destination, _integer(move.get("card"), 0, 51, "card")
    if not isinstance(move, Sequence) or isinstance(move, (str, bytes)) or len(move) != 3:
        raise InvalidMove("expected a primitive move triple")
    return (
        _integer(move[0], 0, 11, "source"),
        _integer(move[1], 0, 11, "destination"),
        _integer(move[2], 0, 51, "card"),
    )


class MatchedKlondike:
    __slots__ = ("tableau", "hidden", "stock", "waste", "foundations", "steps")

    def __init__(self, deal: Sequence[int]):
        if len(deal) != 52 or any(type(card) is not int for card in deal) or set(deal) != FULL_DECK:
            raise ValueError("deal must contain each canonical card ID exactly once")
        cursor = 0
        self.tableau = []
        for length in range(1, 8):
            self.tableau.append(list(deal[cursor:cursor + length]))
            cursor += length
        self.hidden = list(range(7))
        self.stock = deque(deal[28:])
        self.waste = []
        self.foundations = [0] * 4
        self.steps = 0

    @classmethod
    def from_position(cls, tableau, hidden, stock, waste, foundations):
        """Create a checked physical midgame, useful for independent tests."""
        state = cls.__new__(cls)
        state.tableau = [list(pile) for pile in tableau]
        state.hidden = list(hidden)
        state.stock = deque(stock)
        state.waste = list(waste)
        state.foundations = list(foundations)
        state.steps = 0
        state.validate_position()
        return state

    def validate_position(self) -> None:
        if len(self.tableau) != 7 or len(self.hidden) != 7 or len(self.foundations) != 4:
            raise ValueError("invalid number of locations")
        cards = list(self.stock) + self.waste
        for pile, hidden in zip(self.tableau, self.hidden):
            if type(hidden) is not int or not 0 <= hidden < len(pile) + (not pile):
                raise ValueError("a nonempty pile must have an exposed card")
            for lower, upper in zip(pile[hidden:], pile[hidden + 1:]):
                if not self.can_build(upper, [lower]):
                    raise ValueError("exposed tableau run is not packed")
            cards.extend(pile)
        for suit, height in enumerate(self.foundations):
            if type(height) is not int or not 0 <= height <= 13:
                raise ValueError("invalid foundation height")
            cards.extend(range(13 * suit, 13 * suit + height))
        if len(cards) != 52 or any(type(card) is not int for card in cards) or set(cards) != FULL_DECK:
            raise ValueError("position does not conserve all 52 distinct cards")

    @staticmethod
    def can_build(card: int, pile: Sequence[int]) -> bool:
        if not pile:
            return card % 13 == 12
        below = pile[-1]
        return card % 13 + 1 == below % 13 and (card // 13) % 2 != (below // 13) % 2

    def is_won(self) -> bool:
        return self.foundations == [13] * 4

    def apply(self, move) -> None:
        source, destination, card = decode_move(move)
        if source == destination == 0:
            if card != 0:
                raise InvalidMove("draw must use canonical (0,0,0)")
            if self.stock:
                for _ in range(min(3, len(self.stock))):
                    self.waste.append(self.stock.popleft())
            elif self.waste:
                self.stock = deque(self.waste)
                self.waste.clear()
            else:
                raise InvalidMove("cannot draw or recycle an empty deck")
            self.steps += 1
            return
        if source == destination or destination == 0:
            raise InvalidMove("invalid source/destination pair")

        if source == 0:
            if not self.waste or self.waste[-1] != card:
                raise InvalidMove("only the waste top can move")
            moving = [card]
            cut = None
        elif source <= 4:
            suit = source - 1
            height = self.foundations[suit]
            if height == 0 or card != 13 * suit + height - 1:
                raise InvalidMove("only the matching foundation top can move")
            moving = [card]
            cut = None
        else:
            index = source - 5
            pile = self.tableau[index]
            try:
                cut = pile.index(card)
            except ValueError as error:
                raise InvalidMove("source pile does not contain the named card") from error
            if cut < self.hidden[index]:
                raise InvalidMove("cannot move a face-down card")
            moving = pile[cut:]
            if any(not self.can_build(upper, [lower]) for lower, upper in zip(moving, moving[1:])):
                raise InvalidMove("moving group is not packed")

        if destination <= 4:
            suit = destination - 1
            if source <= 4 and source != 0:
                raise InvalidMove("foundation-to-foundation moves are forbidden")
            if len(moving) != 1 or card // 13 != suit or card % 13 != self.foundations[suit]:
                raise InvalidMove("foundation must ascend in its own suit")
        elif not self.can_build(card, self.tableau[destination - 5]):
            raise InvalidMove("illegal tableau destination")

        if source == 0:
            self.waste.pop()
        elif source <= 4:
            self.foundations[source - 1] -= 1
        else:
            index = source - 5
            del self.tableau[index][cut:]
            if self.hidden[index] and len(self.tableau[index]) == self.hidden[index]:
                self.hidden[index] -= 1

        if destination <= 4:
            self.foundations[destination - 1] += 1
        else:
            self.tableau[destination - 5].extend(moving)
        self.steps += 1


def verify_win(deal: Sequence[int], moves: Sequence) -> dict:
    """Raise on any illegal move or incomplete finish; return a trace digest."""
    game = MatchedKlondike(deal)
    digest = hashlib.sha256()
    for index, supplied in enumerate(moves):
        try:
            move = decode_move(supplied)
            game.apply(move)
        except InvalidMove as error:
            raise InvalidMove(f"move {index}: {error}") from error
        digest.update(bytes(move))
    if not game.is_won():
        raise InvalidMove("trace does not finish with all 52 foundation cards")
    game.validate_position()
    return {"moves": game.steps, "primitive_trace_sha256": digest.hexdigest(), "independently_verified": True}
