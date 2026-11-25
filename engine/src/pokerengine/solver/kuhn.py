"""Kuhn poker: 3 cards (J, Q, K), ante 1, one betting round of pass / bet.

Player 0 acts first.  Game value for player 0 is -1/18.
Actions: ``"p"`` (pass / check / fold) and ``"b"`` (bet 1 / call).
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from typing import NamedTuple

from .cfr import CHANCE, Game

CARDS = "JQK"
KUHN_VALUE = -1.0 / 18.0
_TERMINAL = {"pp", "bp", "bb", "pbp", "pbb"}


class KuhnState(NamedTuple):
    """Dealt cards (player0, player1) as ranks 0..2, or None before the deal; action history."""

    cards: tuple[int, int] | None
    history: str


class KuhnPoker(Game):
    """Kuhn poker as a :class:`~pokerengine.solver.cfr.Game`."""

    def initial_state(self) -> KuhnState:
        return KuhnState(None, "")

    def is_terminal(self, state: KuhnState) -> bool:
        return state.history in _TERMINAL

    def utility(self, state: KuhnState, player: int) -> float:
        assert state.cards is not None
        c0, c1 = state.cards
        h = state.history
        if h == "bp":
            u0 = 1.0
        elif h == "pbp":
            u0 = -1.0
        else:
            stake = 2.0 if h.endswith("bb") else 1.0
            u0 = stake if c0 > c1 else -stake
        return u0 if player == 0 else -u0

    def current_player(self, state: KuhnState) -> int:
        if state.cards is None:
            return CHANCE
        return len(state.history) % 2

    def chance_outcomes(self, state: KuhnState) -> Sequence[tuple[Hashable, float]]:
        return [((a, b), 1.0 / 6.0) for a in range(3) for b in range(3) if a != b]

    def legal_actions(self, state: KuhnState) -> Sequence[Hashable]:
        return ("p", "b")

    def infoset_key(self, state: KuhnState, player: int) -> str:
        assert state.cards is not None
        return f"{CARDS[state.cards[player]]}:{state.history}"

    def apply(self, state: KuhnState, action: Hashable) -> KuhnState:
        if state.cards is None:
            assert isinstance(action, tuple)
            return KuhnState((action[0], action[1]), "")
        assert isinstance(action, str)
        return KuhnState(state.cards, state.history + action)
