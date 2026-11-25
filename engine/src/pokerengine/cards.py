"""Card encoding: cards are ints 0..51 where ``card = rank * 4 + suit``.

Rank 0 is '2' and rank 12 is 'A'; suits are ordered ``c, d, h, s`` (0..3).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

RANKS = "23456789TJQKA"
SUITS = "cdhs"
NUM_CARDS = 52
FULL_DECK: tuple[int, ...] = tuple(range(NUM_CARDS))


class CardError(ValueError):
    """Raised for malformed cards, bad card strings or duplicate cards."""


def make_card(rank: int, suit: int) -> int:
    if not 0 <= rank < 13:
        raise CardError(f"rank out of range 0..12: {rank!r}")
    if not 0 <= suit < 4:
        raise CardError(f"suit out of range 0..3: {suit!r}")
    return rank * 4 + suit


def rank_of(card: int) -> int:
    return validate_card(card) >> 2


def suit_of(card: int) -> int:
    return validate_card(card) & 3


def validate_card(card: int) -> int:
    if isinstance(card, bool) or not isinstance(card, int | _np_int()):
        raise CardError(f"card must be an int 0..51, got {card!r}")
    if not 0 <= card < NUM_CARDS:
        raise CardError(f"card out of range 0..51: {card!r}")
    return int(card)


def _np_int():
    import numpy as np

    return np.integer


def parse_card(text: str) -> int:
    """Parse a two-character card like ``"As"`` or ``"td"`` (rank case-insensitive)."""
    if not isinstance(text, str):
        raise CardError(f"card string expected, got {text!r}")
    s = text.strip()
    if len(s) != 2:
        raise CardError(f"invalid card {text!r}: expected 2 characters like 'As'")
    r = RANKS.find(s[0].upper())
    u = SUITS.find(s[1].lower())
    if r < 0:
        raise CardError(f"invalid rank {s[0]!r} in card {text!r} (valid: {RANKS})")
    if u < 0:
        raise CardError(f"invalid suit {s[1]!r} in card {text!r} (valid: {SUITS})")
    return r * 4 + u


def parse_cards(text: str, *, allow_duplicates: bool = False) -> list[int]:
    """Parse ``"AsKd"``, ``"As Kd"`` or ``"As,Kd"`` into a list of card ints."""
    if not isinstance(text, str):
        raise CardError(f"card string expected, got {text!r}")
    s = "".join(ch for ch in text if not ch.isspace() and ch != ",")
    if len(s) % 2:
        raise CardError(f"invalid card string {text!r}: odd number of characters")
    cards = [parse_card(s[i : i + 2]) for i in range(0, len(s), 2)]
    if not allow_duplicates:
        check_no_duplicates(cards)
    return cards


def card_str(card: int) -> str:
    c = validate_card(card)
    return RANKS[c >> 2] + SUITS[c & 3]


def cards_str(cards: Iterable[int]) -> str:
    return "".join(card_str(c) for c in cards)


def check_no_duplicates(cards: Iterable[int]) -> None:
    seen: set[int] = set()
    for c in cards:
        c = validate_card(c)
        if c in seen:
            raise CardError(f"duplicate card: {card_str(c)}")
        seen.add(c)


def to_cards(spec: str | Sequence[int] | None) -> list[int]:
    """Normalise a card spec (string or iterable of ints/strings) to a list of ints."""
    if spec is None:
        return []
    if isinstance(spec, str):
        return parse_cards(spec)
    out: list[int] = []
    for c in spec:
        out.append(parse_card(c) if isinstance(c, str) else validate_card(c))
    check_no_duplicates(out)
    return out


def deck(excluding: Iterable[int] = ()) -> list[int]:
    """Full deck minus ``excluding``."""
    dead = {validate_card(c) for c in excluding}
    return [c for c in FULL_DECK if c not in dead]
