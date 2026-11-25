"""Fast 5/6/7-card poker hand evaluator.

Returned ranks are dense ints in ``0..7461`` where HIGHER IS BETTER (7462 distinct
5-card hand classes; royal flush = 7461). Equal ranks tie.

Method (table based, built once at import, ~0.5 s):

* Non-flush hands: the multiset of ranks is encoded as ``sum(5**rank)`` (base-5 digits are
  the per-rank counts, so there are no carries) and looked up in a table covering every
  5-, 6- and 7-card rank multiset (~74k entries).
* Flush hands: when a suit holds >= 5 cards, its 13-bit rank mask indexes an 8192-entry
  table (straight flush, else the best five flush ranks). With <= 7 cards a flush always
  beats any non-flush holding of the same cards (quads/full house cannot coexist with a
  5-card flush in 7 cards), so no further comparison is needed.

Scalar ``evaluate`` sums a per-card packed int (rank key | suit counts) and does one dict
lookup. ``evaluate_batch`` does the same with NumPy gathers and ``searchsorted``.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .cards import NUM_CARDS, CardError, parse_cards

CATEGORY_NAMES: tuple[str, ...] = (
    "High Card",
    "Pair",
    "Two Pair",
    "Three of a Kind",
    "Straight",
    "Flush",
    "Full House",
    "Four of a Kind",
    "Straight Flush",
)
NUM_RANKS = 7462

_WHEEL_MASK = (1 << 12) | 0b1111  # A,2,3,4 bits (the 5 is added by the straight test)


def _straight_top(mask: int) -> int:
    """Highest straight top rank (3 = wheel, 4 = six-high ... 12 = ace-high) or -1."""
    for top in range(12, 3, -1):
        window = 0b11111 << (top - 4)
        if mask & window == window:
            return top
    if mask & _WHEEL_MASK == _WHEEL_MASK:
        return 3
    return -1


def _pack(cat: int, kickers: Sequence[int]) -> int:
    raw = cat << 20
    shift = 16
    for k in kickers:
        raw |= k << shift
        shift -= 4
    return raw


def _raw_from_counts(c: Sequence[int]) -> int:
    desc = [r for r in range(12, -1, -1) if c[r]]
    quads = [r for r in desc if c[r] == 4]
    trips = [r for r in desc if c[r] == 3]
    pairs = [r for r in desc if c[r] == 2]
    if quads:
        q = quads[0]
        return _pack(7, [q, max(r for r in desc if r != q)])
    if trips and (len(trips) > 1 or pairs):
        return _pack(6, [trips[0], max(trips[1:] + pairs)])
    mask = 0
    for r in desc:
        mask |= 1 << r
    top = _straight_top(mask)
    if top >= 0:
        return _pack(4, [top])
    if trips:
        t = trips[0]
        return _pack(3, [t] + [r for r in desc if r != t][:2])
    if len(pairs) >= 2:
        p1, p2 = pairs[0], pairs[1]
        return _pack(2, [p1, p2, max(r for r in desc if r != p1 and r != p2)])
    if pairs:
        p = pairs[0]
        return _pack(1, [p] + [r for r in desc if r != p][:3])
    return _pack(0, desc[:5])


def _raw_from_flush_mask(mask: int) -> int:
    top = _straight_top(mask)
    if top >= 0:
        return _pack(8, [top])
    ranks = [r for r in range(12, -1, -1) if mask >> r & 1]
    return _pack(5, ranks[:5])


def _enumerate_counts(n: int):
    """Yield (key, counts) for every rank multiset of n cards (each rank 0..4 times)."""
    counts = [0] * 13

    def rec(rank: int, left: int, key: int):
        if rank == 13:
            if left == 0:
                yield key, counts
            return
        if left > 4 * (13 - rank):
            return
        for k in range(min(4, left) + 1):
            counts[rank] = k
            yield from rec(rank + 1, left - k, key + k * 5**rank)
        counts[rank] = 0

    yield from rec(0, n, 0)


def _build():
    nf_raw: dict[int, int] = {}
    for n in (5, 6, 7):
        for key, counts in _enumerate_counts(n):
            nf_raw[key] = _raw_from_counts(counts)
    fl_raw: dict[int, int] = {}
    for mask in range(1 << 13):
        if mask.bit_count() >= 5:
            fl_raw[mask] = _raw_from_flush_mask(mask)

    distinct = sorted(set(nf_raw.values()) | set(fl_raw.values()))
    assert len(distinct) == NUM_RANKS, len(distinct)
    dense = {raw: i for i, raw in enumerate(distinct)}

    cat_start = [0] * 9
    for i, raw in enumerate(distinct):
        cat = raw >> 20
        if i == 0 or (distinct[i - 1] >> 20) != cat:
            cat_start[cat] = i
    rank_cat = np.array([r >> 20 for r in distinct], dtype=np.int8)

    nf = {k: dense[v] for k, v in nf_raw.items()}
    fl = [dense[fl_raw[m]] if m in fl_raw else -1 for m in range(1 << 13)]
    return nf, fl, cat_start, rank_cat


_NF, _FLUSH, _CAT_START, RANK_TO_CATEGORY = _build()

_KEYS = np.array(sorted(_NF), dtype=np.int64)
_VALS = np.array([_NF[k] for k in _KEYS.tolist()], dtype=np.int16)
_FLUSH_NP = np.array(_FLUSH, dtype=np.int16)

# Packed per-card value: low 32 bits = 5**rank, bits 32+4*suit = suit counter.
_CARD_PACKED_PY: list[int] = [(5 ** (c >> 2)) + (1 << (32 + 4 * (c & 3))) for c in range(52)]
_CARD_PACKED = np.array(_CARD_PACKED_PY, dtype=np.int64)
_SUIT_SHIFTS = np.array([0, 4, 8, 12], dtype=np.int64)
_LOW32 = (1 << 32) - 1


def evaluate(cards: Sequence[int]) -> int:
    """Rank of the best 5-card hand from 5, 6 or 7 distinct cards (higher is better)."""
    n = len(cards)
    if n < 5 or n > 7:
        raise CardError(f"evaluate needs 5 to 7 cards, got {n}")
    if len(set(cards)) != n:
        raise CardError("duplicate cards in hand")
    try:
        if min(cards) < 0:
            raise IndexError
        tot = 0
        for c in cards:
            tot += _CARD_PACKED_PY[c]
    except (IndexError, TypeError):
        raise CardError(f"cards must be ints in 0..51: {list(cards)!r}") from None
    sc = tot >> 32
    if sc & 0x4444:  # some suit has >= 4 cards: check for >= 5
        for s in range(4):
            if (sc >> (4 * s)) & 15 >= 5:
                mask = 0
                for c in cards:
                    if c & 3 == s:
                        mask |= 1 << (c >> 2)
                return _FLUSH[mask]
    return _NF[tot & _LOW32]


def evaluate_str(text: str) -> int:
    """Evaluate cards given as a string, e.g. ``evaluate_str("AsKsQsJsTs")``."""
    return evaluate(parse_cards(text))


def evaluate_batch(cards: np.ndarray, *, check: bool = False) -> np.ndarray:
    """Vectorised evaluation of an ``(N, k)`` array of cards, ``k`` in 5..7.

    Returns an ``(N,)`` int16 array of ranks. Cards within a row must be distinct and in
    0..51; pass ``check=True`` to validate (slower), otherwise invalid input gives
    undefined results.
    """
    a = np.asarray(cards)
    if a.ndim != 2 or not 5 <= a.shape[1] <= 7:
        raise CardError(f"expected an (N, 5..7) array, got shape {a.shape}")
    if check:
        if a.size and (a.min() < 0 or a.max() >= NUM_CARDS):
            raise CardError("cards must be in 0..51")
        s = np.sort(a, axis=1)
        if (s[:, 1:] == s[:, :-1]).any():
            raise CardError("duplicate cards in a row")
    n = a.shape[0]
    tot = _CARD_PACKED[a].sum(axis=1)
    idx = np.searchsorted(_KEYS, tot & _LOW32)
    out = _VALS[idx]
    sc = tot >> 32
    counts = (sc[:, None] >> _SUIT_SHIFTS) & 15
    rows = np.nonzero(counts.max(axis=1) >= 5)[0]
    if rows.size:
        sub = a[rows].astype(np.int64)
        fsuit = counts[rows].argmax(axis=1)
        in_suit = (sub & 3) == fsuit[:, None]
        mask = (in_suit * (1 << (sub >> 2))).sum(axis=1)
        out[rows] = _FLUSH_NP[mask]
    assert out.shape == (n,)
    return out


def hand_category_index(rank: int) -> int:
    """Category 0 (High Card) .. 8 (Straight Flush) of an evaluator rank."""
    if not 0 <= rank < NUM_RANKS:
        raise ValueError(f"rank out of range 0..{NUM_RANKS - 1}: {rank!r}")
    return int(RANK_TO_CATEGORY[rank])


def hand_category(rank: int) -> str:
    """Category name of an evaluator rank, e.g. ``"Full House"``."""
    return CATEGORY_NAMES[hand_category_index(rank)]
