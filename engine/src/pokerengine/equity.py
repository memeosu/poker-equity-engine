"""Equity calculation: exact enumeration and seeded Monte Carlo, for 2+ players.

Each player is a single hand (``"AsKd"``, ``(c1, c2)``) or a range (``"TT+, AKs"``, a list
of combos). Ranges are weighted uniformly over all *valid joint assignments*: combos that
share a card with each other, the board or the dead cards are excluded. Exact enumeration
visits every valid (joint hands, board runout) pair once; Monte Carlo rejection-samples
joint hands and draws runouts uniformly, which targets the same distribution.

``equity`` per player = P(win outright) + sum over ties of (1 / number of tied players).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np

from .cards import NUM_CARDS, CardError, card_str, to_cards
from .evaluator import evaluate_batch
from .ranges import make_combo, parse_range

PlayerSpec = "str | Sequence[int] | Sequence[Combo]"

_CHUNK = 200_000  # hole+board rows evaluated per batch
_HARD_EXACT_CAP = 400_000_000


@dataclass(frozen=True)
class EquityResult:
    """Per-player results, in input order.

    equity: expected share of the pot (ties split). win: P(win outright, no tie).
    tie: P(tie for best hand, however many players). stderr: standard error of the
    equity estimate (0.0 for exact). samples: boards (exact) or iterations (Monte Carlo)
    evaluated. method: ``"exact"`` or ``"montecarlo"``.
    """

    equity: tuple[float, ...]
    win: tuple[float, ...]
    tie: tuple[float, ...]
    stderr: tuple[float, ...]
    samples: int
    method: str
    players: tuple[str, ...]
    board: tuple[int, ...]

    def as_dict(self) -> dict:
        return {
            "equity": list(self.equity),
            "win": list(self.win),
            "tie": list(self.tie),
            "stderr": list(self.stderr),
            "samples": self.samples,
            "method": self.method,
            "players": list(self.players),
            "board": [card_str(c) for c in self.board],
        }


# ------------------------------------------------------------------ input handling


def _player_combos(spec, blocked: int, label_out: list[str]) -> np.ndarray:
    """Return (n, 2) uint8 combos of a player not touching ``blocked`` mask."""
    if isinstance(spec, str):
        combos = parse_range(spec)
        label_out.append(spec.strip())
    else:
        seq = list(spec)
        if not seq:
            raise ValueError("empty player range")
        if all(isinstance(x, int | np.integer) and not isinstance(x, bool) for x in seq):
            if len(seq) != 2:
                raise ValueError("a single hand must have exactly 2 cards")
            combos = [make_combo(int(seq[0]), int(seq[1]))]
        else:
            combos = sorted({make_combo(int(a), int(b)) for a, b in seq})
        label_out.append(" ".join(f"{card_str(a)}{card_str(b)}" for a, b in combos[:3]))
    for a, b in combos:
        if not (0 <= b < a < NUM_CARDS):
            raise CardError(f"invalid combo {(a, b)!r}")
    arr = np.array(combos, dtype=np.int64)
    masks = (np.int64(1) << arr[:, 0]) | (np.int64(1) << arr[:, 1])
    keep = (masks & blocked) == 0
    if len(arr) == 1 and not keep[0]:
        raise CardError(f"hand {label_out[-1]!r} overlaps the board or dead cards")
    arr = arr[keep]
    if len(arr) == 0:
        raise ValueError(f"player {label_out[-1]!r} has no combos left after card removal")
    return arr.astype(np.uint8)


def _mask_of(cards: Sequence[int]) -> int:
    m = 0
    for c in cards:
        m |= 1 << c
    return m


@lru_cache(maxsize=64)
def _combinations(n: int, k: int) -> np.ndarray:
    """All k-subsets of range(n) as a read-only (C(n,k), k) uint8 array, lexicographic."""
    if k == 0:
        out = np.zeros((1, 0), dtype=np.uint8)
    elif k > n:
        out = np.zeros((0, k), dtype=np.uint8)
    elif k == 1:
        out = np.arange(n, dtype=np.uint8)[:, None]
    else:
        parts = []
        for i in range(n - k + 1):
            sub = _combinations(n - i - 1, k - 1)
            head = np.full((len(sub), 1), i, dtype=np.uint8)
            parts.append(np.hstack([head, sub + np.uint8(i + 1)]))
        out = np.vstack(parts)
    out.setflags(write=False)
    return out


def _enumerate_joint(masks: list[np.ndarray], cap: int) -> np.ndarray | None:
    """All index tuples (J, P) with pairwise-disjoint hands; None if it exceeds ``cap``."""
    idx = np.arange(len(masks[0]), dtype=np.int32)[:, None]
    used = masks[0].copy()
    for m in masks[1:]:
        if len(used) * len(m) > 4 * cap:
            return None
        ok = (used[:, None] & m[None, :]) == 0
        r, c = np.nonzero(ok)
        if len(r) > cap:
            return None
        idx = np.hstack([idx[r], c.astype(np.int32)[:, None]])
        used = used[r] | m[c]
    return idx


class _Acc:
    def __init__(self, p: int):
        self.n = 0
        self.share = np.zeros(p)
        self.share2 = np.zeros(p)
        self.sole = np.zeros(p)
        self.tied = np.zeros(p)

    def add(self, ranks: np.ndarray) -> None:
        """ranks: (B, P) evaluator ranks."""
        best = ranks.max(axis=1)
        w = ranks == best[:, None]
        nw = w.sum(axis=1)
        share = w / nw[:, None]
        self.n += ranks.shape[0]
        self.share += share.sum(axis=0)
        self.share2 += (share * share).sum(axis=0)
        solo = (nw == 1)[:, None]
        self.sole += (w & solo).sum(axis=0)
        self.tied += (w & ~solo).sum(axis=0)


def _score(holes: np.ndarray, board_known: np.ndarray, runout: np.ndarray, acc: _Acc) -> None:
    """holes (B,P,2), board_known (kb,), runout (B,k) -> accumulate."""
    b = holes.shape[0]
    p = holes.shape[1]
    kb = len(board_known)
    cards = np.empty((b, 7), dtype=np.uint8)
    if kb:
        cards[:, 2 : 2 + kb] = board_known
    cards[:, 2 + kb :] = runout
    ranks = np.empty((b, p), dtype=np.int16)
    for i in range(p):
        cards[:, :2] = holes[:, i, :]
        ranks[:, i] = evaluate_batch(cards)
    acc.add(ranks)


def _finish(acc: _Acc, method: str, labels, board, exact: bool) -> EquityResult:
    n = acc.n
    eq = acc.share / n
    if exact or n < 2:
        se = np.zeros_like(eq)
    else:
        var = np.maximum(acc.share2 / n - eq * eq, 0.0) * n / (n - 1)
        se = np.sqrt(var / n)
    return EquityResult(
        equity=tuple(float(x) for x in eq),
        win=tuple(float(x) for x in acc.sole / n),
        tie=tuple(float(x) for x in acc.tied / n),
        stderr=tuple(float(x) for x in se),
        samples=n,
        method=method,
        players=tuple(labels),
        board=tuple(board),
    )


# ------------------------------------------------------------------ exact


def _exact(combo_arrs, masks, joint, known_mask, board, k) -> _Acc:
    p = len(combo_arrs)
    acc = _Acc(p)
    all_cards = np.arange(NUM_CARDS, dtype=np.int64)
    board_known = np.array(board, dtype=np.uint8)
    used_all = np.zeros(len(joint), dtype=np.int64)
    for i in range(p):
        used_all |= masks[i][joint[:, i]]
    used_all |= known_mask
    m_rem = NUM_CARDS - bin(known_mask).count("1") - 2 * p
    combos_idx = _combinations(m_rem, k)
    c = len(combos_idx)
    for c0 in range(0, c, _CHUNK):
        cidx = combos_idx[c0 : c0 + _CHUNK].astype(np.intp)
        jc = max(1, _CHUNK // len(cidx))
        for j0 in range(0, len(joint), jc):
            jj = joint[j0 : j0 + jc]
            used = used_all[j0 : j0 + jc]
            free = ((used[:, None] >> all_cards) & 1) == 0
            rem = np.nonzero(free)[1].reshape(len(jj), m_rem)
            runouts = rem[:, cidx]  # (J, C, k)
            nj, nc = runouts.shape[:2]
            holes = np.stack([combo_arrs[i][jj[:, i]] for i in range(p)], axis=1)  # (J,P,2)
            holes = np.repeat(holes, nc, axis=0)
            _score(holes, board_known, runouts.reshape(nj * nc, k), acc)
    return acc


# ------------------------------------------------------------------ Monte Carlo


def _monte_carlo(combo_arrs, masks, known_mask, board, k, iterations, rng) -> _Acc:
    p = len(combo_arrs)
    acc = _Acc(p)
    sizes = [len(a) for a in combo_arrs]
    single = all(s == 1 for s in sizes)
    board_known = np.array(board, dtype=np.uint8)
    all_cards = np.arange(NUM_CARDS, dtype=np.int64)
    chunk = 50_000
    attempts = 0
    while acc.n < iterations:
        want = min(chunk, iterations - acc.n)
        # oversample when rejection is possible
        draw = want if single else int(want * 1.3) + 16
        idx = np.stack([rng.integers(0, s, size=draw) for s in sizes], axis=1)
        used = np.full(draw, known_mask, dtype=np.int64)
        ok = np.ones(draw, dtype=bool)
        for i in range(p):
            m = masks[i][idx[:, i]]
            ok &= (used & m) == 0
            used |= m
        if not ok.all():
            idx, used = idx[ok], used[ok]
        attempts += draw
        if len(idx) == 0:
            if attempts > 200_000 and acc.n == 0:
                raise ValueError("no valid joint hand assignment found (ranges conflict)")
            continue
        if len(idx) > want:
            idx, used = idx[:want], used[:want]
        nrow = len(idx)
        if k:
            r = rng.random((nrow, NUM_CARDS))
            r[((used[:, None] >> all_cards) & 1).astype(bool)] = 2.0
            runout = np.argpartition(r, k - 1, axis=1)[:, :k].astype(np.uint8)
        else:
            runout = np.zeros((nrow, 0), dtype=np.uint8)
        holes = np.stack([combo_arrs[i][idx[:, i]] for i in range(p)], axis=1)
        _score(holes, board_known, runout, acc)
    return acc


# ------------------------------------------------------------------ public API


def equity(
    players: Sequence,
    board: str | Sequence[int] = (),
    dead: str | Sequence[int] = (),
    method: str = "auto",
    iterations: int = 100_000,
    seed: int | None = None,
    exact_limit: int = 8_000_000,
) -> EquityResult:
    """Equity of 2+ players (hands or ranges) against each other.

    players: each a hand ("AsKd", (c1, c2)) or range ("TT+, AKs", list of combos).
    board: 0, 3, 4 or 5 known board cards ("Ah7d2c" or ints). dead: other removed cards.
    method: "exact" enumerates everything (error above ~4e8 evaluations); "montecarlo"
        samples ``iterations`` (hands, runout) draws with ``seed``; "auto" picks exact
        when the number of hand evaluations is <= ``exact_limit``, else Monte Carlo.
    """
    if len(players) < 2:
        raise ValueError("need at least 2 players")
    if len(players) > 10:
        raise ValueError("at most 10 players")
    if method not in ("auto", "exact", "montecarlo"):
        raise ValueError(f"unknown method {method!r}")
    board_l = to_cards(board)
    dead_l = to_cards(dead)
    if len(board_l) not in (0, 3, 4, 5):
        raise ValueError("board must have 0, 3, 4 or 5 cards")
    if set(board_l) & set(dead_l):
        raise CardError("board and dead cards overlap")
    known_mask = _mask_of(board_l) | _mask_of(dead_l)
    k = 5 - len(board_l)

    labels: list[str] = []
    combo_arrs = [_player_combos(spec, known_mask, labels) for spec in players]
    masks = [
        (np.int64(1) << a[:, 0].astype(np.int64)) | (np.int64(1) << a[:, 1].astype(np.int64))
        for a in combo_arrs
    ]
    p = len(players)
    if all(len(a) == 1 for a in combo_arrs):  # fixed hands: detect duplicates up front
        tot = known_mask
        for m in masks:
            if tot & int(m[0]):
                raise CardError("players' hands overlap with each other, the board or dead cards")
            tot |= int(m[0])

    joint = None
    cost = None
    if method != "montecarlo":
        bound = 1
        for a in combo_arrs:
            bound *= len(a)
        cap = 5_000_000 if method == "auto" else 50_000_000
        if method == "exact" or bound <= cap:
            joint = _enumerate_joint(masks, cap)
        if joint is not None:
            if len(joint) == 0:
                raise ValueError("no valid joint hand assignment (ranges conflict)")
            m_rem = NUM_CARDS - bin(known_mask).count("1") - 2 * p
            cost = len(joint) * comb(m_rem, k) * p
    use_exact = method == "exact" or (method == "auto" and cost is not None and cost <= exact_limit)
    if method == "exact":
        if joint is None:
            raise ValueError("range combination too large for exact enumeration")
        if cost > _HARD_EXACT_CAP:
            raise ValueError(f"exact enumeration needs ~{cost:,} evaluations; use montecarlo")

    if use_exact:
        acc = _exact(combo_arrs, masks, joint, known_mask, board_l, k)
        return _finish(acc, "exact", labels, board_l, True)
    if iterations < 1:
        raise ValueError("iterations must be >= 1")
    rng = np.random.default_rng(seed)
    acc = _monte_carlo(combo_arrs, masks, known_mask, board_l, k, iterations, rng)
    return _finish(acc, "montecarlo", labels, board_l, False)
