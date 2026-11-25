"""Leduc hold'em (standard rules, suit-abstracted).

Deck J, Q, K x 2 suits (6 cards).  Each player antes 1 and gets one private card; round 1
has raise size 2, then one public card is dealt and round 2 has raise size 4.  At most two
raises per round.  Player 0 acts first in both rounds.  A pair with the public card beats
any non-pair; otherwise the higher rank wins; equal ranks split.  Since suits never matter,
cards are represented by rank only, which yields 288 information sets
(round 1: 3 cards x 6 betting nodes; round 2: 3 x 3 x 5 round-1 endings x 6 betting nodes).

Actions: ``"f"`` fold, ``"c"`` check / call, ``"r"`` bet / raise.
Known game value for player 0: about -0.0856.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from typing import NamedTuple

from .cfr import CHANCE, Game

RANKS = "JQK"
RAISE_SIZE = (2, 4)
MAX_RAISES = 2
LEDUC_VALUE = -0.0856  # approximate known value for player 0
LEDUC_NUM_INFOSETS = 288


class LeducState(NamedTuple):
    """Full Leduc state (immutable)."""

    priv: tuple[int, int] | None
    pub: int | None
    hist: str
    bets: tuple[int, int]
    rnd: int
    nraises: int
    rlen: int  # actions taken so far in the current round
    player: int
    folder: int  # -1 if nobody folded
    done: bool


class LeducPoker(Game):
    """Leduc hold'em as a :class:`~pokerengine.solver.cfr.Game`."""

    def initial_state(self) -> LeducState:
        return LeducState(None, None, "", (1, 1), 0, 0, 0, 0, -1, False)

    def is_terminal(self, state: LeducState) -> bool:
        return state.done

    def utility(self, state: LeducState, player: int) -> float:
        assert state.priv is not None
        b0, b1 = state.bets
        if state.folder >= 0:
            u0 = -float(b0) if state.folder == 0 else float(b1)
        else:
            assert state.pub is not None
            c0, c1 = state.priv
            s0 = (c0 == state.pub, c0)
            s1 = (c1 == state.pub, c1)
            if s0 > s1:
                u0 = float(b1)
            elif s0 < s1:
                u0 = -float(b0)
            else:
                u0 = 0.0
        return u0 if player == 0 else -u0

    def current_player(self, state: LeducState) -> int:
        if state.priv is None or (state.rnd == 1 and state.pub is None):
            return CHANCE
        return state.player

    def chance_outcomes(self, state: LeducState) -> Sequence[tuple[Hashable, float]]:
        if state.priv is None:
            return [
                ((a, b), (1.0 / 3.0) * (2 - (a == b)) / 5.0) for a in range(3) for b in range(3)
            ]
        c0, c1 = state.priv
        out = []
        for r in range(3):
            left = 2 - (c0 == r) - (c1 == r)
            if left > 0:
                out.append((r, left / 4.0))
        return out

    def legal_actions(self, state: LeducState) -> Sequence[Hashable]:
        facing = max(state.bets) - state.bets[state.player]
        acts: list[Hashable] = []
        if facing > 0:
            acts.append("f")
        acts.append("c")
        if state.nraises < MAX_RAISES:
            acts.append("r")
        return acts

    def infoset_key(self, state: LeducState, player: int) -> str:
        assert state.priv is not None
        pub = RANKS[state.pub] if state.pub is not None else "-"
        return f"{RANKS[state.priv[player]]}|{pub}|{state.hist}"

    def apply(self, state: LeducState, action: Hashable) -> LeducState:
        if state.priv is None:
            assert isinstance(action, tuple)
            return state._replace(priv=(action[0], action[1]))
        if state.rnd == 1 and state.pub is None:
            assert isinstance(action, int)
            return state._replace(pub=action)
        p = state.player
        facing = max(state.bets) - state.bets[p]
        bets = list(state.bets)
        hist = state.hist + str(action)
        if action == "f":
            return state._replace(hist=hist, folder=p, done=True)
        if action == "c":
            bets[p] += facing
            if facing > 0 or state.rlen >= 1:  # call, or second check: round ends
                if state.rnd == 0:
                    return state._replace(
                        hist=hist + "/",
                        bets=(bets[0], bets[1]),
                        rnd=1,
                        nraises=0,
                        rlen=0,
                        player=0,
                    )
                return state._replace(hist=hist, bets=(bets[0], bets[1]), done=True)
            return state._replace(
                hist=hist, bets=(bets[0], bets[1]), rlen=state.rlen + 1, player=1 - p
            )
        if action == "r":
            bets[p] += facing + RAISE_SIZE[state.rnd]
            return state._replace(
                hist=hist,
                bets=(bets[0], bets[1]),
                nraises=state.nraises + 1,
                rlen=state.rlen + 1,
                player=1 - p,
            )
        raise ValueError(f"illegal action {action!r}")
