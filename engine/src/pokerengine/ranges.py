"""Range parsing and 13x13 hand-class grid helpers.

A *combo* is a tuple ``(hi, lo)`` of two distinct card ints with ``hi > lo``. A range is a
list of combos (sorted, unique). Range syntax (comma/whitespace separated tokens)::

    AA  TT+  22-55      pairs (single, plus, dash)
    AKs AKo AK          suited / offsuit / both
    AQo+  A2s+  KTs+    plus: raise the low card up to (high - 1)
    A5s-A2s  T9s-65s    dash: same high card, or same gap
    AhKh                one specific combo
    random              all 1326 combos
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

import numpy as np

from .cards import RANKS, SUITS, CardError, to_cards

Combo = tuple[int, int]

_R = r"[2-9TJQKAtjqka]"
_PAIR = re.compile(rf"^({_R})\1(\+)?$")
_PAIR_DASH = re.compile(rf"^({_R})\1-({_R})\2$")
_NONPAIR = re.compile(rf"^({_R})({_R})([soSO])?(\+)?$")
_NONPAIR_DASH = re.compile(rf"^({_R})({_R})([soSO])?-({_R})({_R})([soSO])?$")
_SPECIFIC = re.compile(r"^([2-9TJQKAtjqka])([cdhsCDHS])([2-9TJQKAtjqka])([cdhsCDHS])$")


class RangeError(ValueError):
    """Raised for unparseable range text."""


def _ri(ch: str) -> int:
    return RANKS.index(ch.upper())


def make_combo(a: int, b: int) -> Combo:
    if a == b:
        raise CardError("a combo needs two distinct cards")
    return (a, b) if a > b else (b, a)


def pair_combos(rank: int) -> list[Combo]:
    return [make_combo(rank * 4 + s1, rank * 4 + s2) for s1 in range(4) for s2 in range(s1)]


def suited_combos(r1: int, r2: int) -> list[Combo]:
    return [make_combo(r1 * 4 + s, r2 * 4 + s) for s in range(4)]


def offsuit_combos(r1: int, r2: int) -> list[Combo]:
    return [make_combo(r1 * 4 + s1, r2 * 4 + s2) for s1 in range(4) for s2 in range(4) if s1 != s2]


def _class_combos(hi: int, lo: int, kind: str | None) -> list[Combo]:
    """kind: None (pair), 's', 'o' or 'b' (both)."""
    if hi == lo:
        return pair_combos(hi)
    if kind == "s":
        return suited_combos(hi, lo)
    if kind == "o":
        return offsuit_combos(hi, lo)
    return suited_combos(hi, lo) + offsuit_combos(hi, lo)


def _norm(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a >= b else (b, a)


def _expand_token(tok: str) -> list[Combo]:
    if tok.lower() in ("random", "any", "*"):
        return [make_combo(a, b) for a in range(52) for b in range(a)]
    m = _SPECIFIC.match(tok)
    if m:
        c1 = _ri(m.group(1)) * 4 + SUITS.index(m.group(2).lower())
        c2 = _ri(m.group(3)) * 4 + SUITS.index(m.group(4).lower())
        if c1 == c2:
            raise RangeError(f"combo {tok!r} repeats a card")
        return [make_combo(c1, c2)]
    m = _PAIR.match(tok)
    if m:
        r = _ri(m.group(1))
        top = 12 if m.group(2) else r
        return [c for x in range(r, top + 1) for c in pair_combos(x)]
    m = _PAIR_DASH.match(tok)
    if m:
        a, b = sorted((_ri(m.group(1)), _ri(m.group(2))))
        return [c for x in range(a, b + 1) for c in pair_combos(x)]
    m = _NONPAIR.match(tok)
    if m:
        hi, lo = _norm(_ri(m.group(1)), _ri(m.group(2)))
        if hi == lo:
            raise RangeError(f"{tok!r}: suited/offsuit flag on a pair")
        kind = m.group(3).lower() if m.group(3) else "b"
        if m.group(4):
            return [c for x in range(lo, hi) for c in _class_combos(hi, x, kind)]
        return _class_combos(hi, lo, kind)
    m = _NONPAIR_DASH.match(tok)
    if m:
        h1, l1 = _norm(_ri(m.group(1)), _ri(m.group(2)))
        h2, l2 = _norm(_ri(m.group(4)), _ri(m.group(5)))
        k1 = m.group(3).lower() if m.group(3) else "b"
        k2 = m.group(6).lower() if m.group(6) else "b"
        if h1 == l1 or h2 == l2:
            raise RangeError(f"{tok!r}: pair mixed into a non-pair range")
        if k1 != k2:
            raise RangeError(f"{tok!r}: both ends must have the same suited/offsuit flag")
        out: list[Combo] = []
        if h1 == h2:
            for x in range(min(l1, l2), max(l1, l2) + 1):
                out += _class_combos(h1, x, k1)
        elif h1 - l1 == h2 - l2:
            for h in range(min(h1, h2), max(h1, h2) + 1):
                out += _class_combos(h, h - (h1 - l1), k1)
        else:
            raise RangeError(f"{tok!r}: ends must share the high card or the same gap")
        return out
    raise RangeError(f"cannot parse range token {tok!r}")


def parse_range(text: str) -> list[Combo]:
    """Parse range text into a sorted list of unique combos."""
    if not isinstance(text, str):
        raise RangeError(f"range text expected, got {text!r}")
    tokens = [t for t in re.split(r"[,\s;]+", text.strip()) if t]
    if not tokens:
        raise RangeError("empty range")
    seen: set[Combo] = set()
    for tok in tokens:
        seen.update(_expand_token(tok))
    return sorted(seen)


def combo_str(combo: Combo) -> str:
    return RANKS[combo[0] >> 2] + SUITS[combo[0] & 3] + RANKS[combo[1] >> 2] + SUITS[combo[1] & 3]


def filter_dead(combos: Iterable[Combo], dead: str | Sequence[int] = ()) -> list[Combo]:
    """Remove combos that contain any dead card (board, other players' hands, ...)."""
    d = set(to_cards(dead))
    return [c for c in combos if c[0] not in d and c[1] not in d]


def range_percent(combos: Sequence[Combo]) -> float:
    """Share of all 1326 starting hands, in percent."""
    return 100.0 * len(combos) / 1326


# ---------------------------------------------------------------- 13x13 grid helpers

_GRID_RANKS = tuple(range(12, -1, -1))  # row/col 0 = Ace ... 12 = Two


# Standard layout: pairs on the diagonal, suited above it, offsuit below it.
GRID_LABELS: tuple[tuple[str, ...], ...] = tuple(
    tuple(
        (
            RANKS[_GRID_RANKS[i]] * 2
            if i == j
            else (
                RANKS[_GRID_RANKS[i]] + RANKS[_GRID_RANKS[j]] + "s"
                if i < j
                else RANKS[_GRID_RANKS[j]] + RANKS[_GRID_RANKS[i]] + "o"
            )
        )
        for j in range(13)
    )
    for i in range(13)
)
HAND_CLASSES: tuple[str, ...] = tuple(lbl for row in GRID_LABELS for lbl in row)
_CLASS_INDEX = {lbl: i for i, lbl in enumerate(HAND_CLASSES)}


def hand_class(c1: int, c2: int) -> str:
    """Label of the class of a starting hand, e.g. ``"AKs"`` or ``"77"``."""
    if c1 == c2:
        raise CardError("a hand needs two distinct cards")
    r1, r2 = c1 >> 2, c2 >> 2
    if r1 < r2:
        r1, r2 = r2, r1
    if r1 == r2:
        return RANKS[r1] * 2
    return RANKS[r1] + RANKS[r2] + ("s" if (c1 & 3) == (c2 & 3) else "o")


def class_index(label: str) -> int:
    """Index 0..168 of a class label in row-major grid order (AA = 0, 22 = 168)."""
    try:
        return _CLASS_INDEX[_canon_label(label)]
    except KeyError:
        raise RangeError(f"not a hand class label: {label!r}") from None


def _canon_label(label: str) -> str:
    if len(label) == 2:
        return label[0].upper() + label[1].upper()
    if len(label) == 3:
        return label[0].upper() + label[1].upper() + label[2].lower()
    return label


def grid_position(label: str) -> tuple[int, int]:
    """(row, col) of a class label in the 13x13 grid (row 0 / col 0 = Ace)."""
    return divmod(class_index(label), 13)


def class_combos(label: str) -> list[Combo]:
    """All combos of a class label (6 for pairs, 4 suited, 12 offsuit)."""
    lbl = HAND_CLASSES[class_index(label)]
    hi, lo = _ri(lbl[0]), _ri(lbl[1])
    return _class_combos(hi, lo, lbl[2] if len(lbl) == 3 else None)


def class_combo_count(label: str) -> int:
    lbl = HAND_CLASSES[class_index(label)]
    return 6 if len(lbl) == 2 else (4 if lbl[2] == "s" else 12)


def classes_to_range(labels: Iterable[str]) -> list[Combo]:
    """Union of the combos of the given class labels (sorted, unique)."""
    seen: set[Combo] = set()
    for lbl in labels:
        seen.update(class_combos(lbl))
    return sorted(seen)


def range_to_grid(combos: Iterable[Combo]) -> np.ndarray:
    """13x13 float array: fraction (0..1) of each class's combos present in the range."""
    grid = np.zeros(169)
    for a, b in set(combos):
        grid[_CLASS_INDEX[hand_class(a, b)]] += 1
    totals = np.array([class_combo_count(lbl) for lbl in HAND_CLASSES], dtype=float)
    return (grid / totals).reshape(13, 13)


def grid_to_range(grid: np.ndarray, threshold: float = 0.5) -> list[Combo]:
    """Inverse of ``range_to_grid`` at class level: classes with value >= threshold."""
    g = np.asarray(grid, dtype=float)
    if g.shape != (13, 13):
        raise ValueError("grid must be 13x13")
    flat = g.reshape(169)
    return classes_to_range(HAND_CLASSES[i] for i in range(169) if flat[i] >= threshold)
