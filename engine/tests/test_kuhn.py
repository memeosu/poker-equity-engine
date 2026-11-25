"""Kuhn poker: CFR+ must reach the known Nash equilibrium family (value -1/18)."""

from __future__ import annotations

import pytest

from pokerengine.solver import CFR, KuhnPoker, compile_game, exploitability, strategy_value


@pytest.fixture(scope="module")
def solved() -> tuple[dict[str, dict[str, float]], float, float]:
    tree = compile_game(KuhnPoker())
    solver = CFR(tree, "cfr+")
    solver.run(5000)
    strat = solver.average_strategy()
    return strat, strategy_value(tree, strat), exploitability(tree, strat)


def test_tree_shape() -> None:
    tree = compile_game(KuhnPoker())
    assert len(tree.infosets) == 12  # 3 cards x {"", "p", "b", "pb"}


def test_game_value_and_exploitability(solved) -> None:  # type: ignore[no-untyped-def]
    _, value, expl = solved
    assert value == pytest.approx(-1 / 18, abs=1e-3)
    assert expl < 1e-3


def test_nash_family(solved) -> None:  # type: ignore[no-untyped-def]
    s, _, _ = solved
    tol = 0.02
    alpha = s["J:"]["b"]
    assert 0.0 <= alpha <= 1 / 3 + tol
    assert s["K:"]["b"] == pytest.approx(3 * alpha, abs=tol * 3)  # P1 with K bets 3*alpha
    assert s["Q:"]["b"] < tol  # P1 with Q never bets first
    assert s["Q:pb"]["b"] == pytest.approx(alpha + 1 / 3, abs=tol)  # P1 Q calls after check-bet
    assert s["J:pb"]["b"] < tol
    assert s["K:pb"]["b"] > 1 - tol
    # Player 2 facing a bet
    assert s["K:b"]["b"] > 1 - tol
    assert s["J:b"]["b"] < tol
    assert s["Q:b"]["b"] == pytest.approx(1 / 3, abs=tol)
    # Player 2 after a check
    assert s["K:p"]["b"] > 1 - tol
    assert s["J:p"]["b"] == pytest.approx(1 / 3, abs=tol)
    assert s["Q:p"]["b"] < tol


def test_terminal_utilities_zero_sum() -> None:
    g = KuhnPoker()
    st = g.apply(g.apply(g.initial_state(), (2, 0)), "b")
    st = g.apply(st, "b")
    assert g.is_terminal(st)
    assert g.utility(st, 0) == 2.0 and g.utility(st, 1) == -2.0
