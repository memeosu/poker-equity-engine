"""Tests for the generic CFR machinery and best-response code (tiny games)."""

from __future__ import annotations

from collections.abc import Hashable, Sequence

import pytest

from pokerengine.solver import (
    CFR,
    CHANCE,
    ChanceSamplingCFR,
    Game,
    KuhnPoker,
    best_response_value,
    compile_game,
    exploitability,
    strategy_value,
)


class RockPaperScissors(Game):
    """Sequential RPS where player 1 cannot see player 0's move (imperfect information)."""

    def initial_state(self) -> tuple[str, ...]:
        return ()

    def is_terminal(self, state: tuple[str, ...]) -> bool:
        return len(state) == 2

    def utility(self, state: tuple[str, ...], player: int) -> float:
        beats = {("r", "s"), ("s", "p"), ("p", "r")}
        a, b = state
        u0 = 1.0 if (a, b) in beats else (-1.0 if (b, a) in beats else 0.0)
        return u0 if player == 0 else -u0

    def current_player(self, state: tuple[str, ...]) -> int:
        return len(state)

    def chance_outcomes(self, state: tuple[str, ...]) -> Sequence[tuple[Hashable, float]]:
        raise AssertionError("no chance")

    def legal_actions(self, state: tuple[str, ...]) -> Sequence[Hashable]:
        return ("r", "p", "s")

    def infoset_key(self, state: tuple[str, ...], player: int) -> str:
        return f"P{player}"

    def apply(self, state: tuple[str, ...], action: Hashable) -> tuple[str, ...]:
        assert isinstance(action, str)
        return (*state, action)


def test_chance_constant() -> None:
    assert CHANCE == -1


def test_compile_counts() -> None:
    tree = compile_game(RockPaperScissors())
    assert len(tree.infosets) == 2
    assert tree.num_nodes == 1 + 3 + 9


@pytest.mark.parametrize("variant", ["cfr", "cfr+"])
def test_rps_converges_to_uniform(variant: str) -> None:
    solver = CFR(RockPaperScissors(), variant)
    solver.run(2000)
    strat = solver.average_strategy()
    for key in ("P0", "P1"):
        for p in strat[key].values():
            assert p == pytest.approx(1 / 3, abs=0.02)
    assert exploitability(solver.tree, strat) < 0.02


def test_best_response_and_exploitability_exact() -> None:
    tree = compile_game(RockPaperScissors())
    always_rock = {"P0": {"r": 1.0, "p": 0.0, "s": 0.0}}  # P1 missing -> uniform
    assert best_response_value(tree, always_rock, 1) == pytest.approx(1.0)
    assert best_response_value(tree, always_rock, 0) == pytest.approx(0.0)
    assert strategy_value(tree, always_rock) == pytest.approx(0.0)
    assert exploitability(tree, always_rock) == pytest.approx(0.5)
    assert exploitability(tree, {}) == pytest.approx(0.0)


def test_hooks_called_every_n() -> None:
    seen: list[int] = []
    solver = CFR(RockPaperScissors())
    solver.run(10, hooks=[lambda s, t: seen.append(t)], hook_every=5)
    assert seen == [5, 10]


def test_regret_matching_plus_keeps_regrets_nonnegative() -> None:
    solver = CFR(KuhnPoker(), "cfr+")
    solver.run(50)
    assert all(r >= 0 for info in solver.tree.infosets.values() for r in info.regret)


def test_vanilla_cfr_converges_on_kuhn() -> None:
    solver = CFR(KuhnPoker(), "cfr")
    solver.run(2000)
    assert exploitability(solver.tree, solver.average_strategy()) < 0.01


def test_mccfr_converges_on_kuhn() -> None:
    solver = ChanceSamplingCFR(KuhnPoker(), "cfr+", seed=1)
    solver.run(20000)
    strat = solver.average_strategy()
    assert exploitability(solver.tree, strat) < 0.02
    assert strategy_value(solver.tree, strat) == pytest.approx(-1 / 18, abs=0.02)


def test_non_zero_sum_rejected() -> None:
    class Bad(RockPaperScissors):
        def utility(self, state: tuple[str, ...], player: int) -> float:
            return 1.0

    with pytest.raises(ValueError):
        compile_game(Bad())
