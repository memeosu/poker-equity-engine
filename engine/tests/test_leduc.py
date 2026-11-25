"""Leduc hold'em: tree sanity and CFR+ convergence."""

from __future__ import annotations

import pytest

from pokerengine.solver import (
    CFR,
    CHANCE,
    LeducPoker,
    compile_game,
    exploitability,
    strategy_value,
)
from pokerengine.solver.leduc import LEDUC_NUM_INFOSETS, LeducState


@pytest.fixture(scope="module")
def tree():  # type: ignore[no-untyped-def]
    return compile_game(LeducPoker())


def test_infoset_count(tree) -> None:  # type: ignore[no-untyped-def]
    # round 1: 3 cards x 6 betting nodes = 18; round 2: 3 x 3 x 5 endings x 6 nodes = 270
    assert len(tree.infosets) == LEDUC_NUM_INFOSETS == 288
    assert len(tree.by_player[0]) + len(tree.by_player[1]) == 288
    assert len(tree.by_player[0]) == 18 // 2 + 135 and len(tree.by_player[1]) == 9 + 135


def test_tree_utilities_zero_sum_and_probabilities() -> None:
    g = LeducPoker()
    terminals = 0

    def walk(s: LeducState, reach: float) -> float:
        nonlocal terminals
        if g.is_terminal(s):
            terminals += 1
            assert g.utility(s, 0) == -g.utility(s, 1)
            assert abs(g.utility(s, 0)) <= 1 + 2 * 2 + 2 * 4 + 1e-9  # bounded by max stake
            return reach
        if g.current_player(s) == CHANCE:
            outs = g.chance_outcomes(s)
            assert sum(p for _, p in outs) == pytest.approx(1.0)
            return sum(walk(g.apply(s, o), reach * p) for o, p in outs)
        return sum(walk(g.apply(s, a), reach) for a in g.legal_actions(s)) / len(g.legal_actions(s))

    assert walk(g.initial_state(), 1.0) == pytest.approx(1.0)
    assert terminals > 0


def test_betting_mechanics() -> None:
    g = LeducPoker()
    s = g.apply(g.apply(g.initial_state(), (2, 0)), "r")
    assert s.bets == (3, 1)
    s = g.apply(s, "r")
    assert s.bets == (3, 5)
    assert g.legal_actions(s) == ["f", "c"]  # raise cap (2) reached
    s = g.apply(s, "c")
    assert s.bets == (5, 5) and g.current_player(s) == CHANCE  # public card next
    s = g.apply(s, 1)
    assert g.current_player(s) == 0 and g.legal_actions(s) == ["c", "r"]
    s = g.apply(s, "r")  # round-2 raise size is 4
    assert s.bets == (9, 5)
    s = g.apply(g.apply(s, "r"), "c")  # P1 raises 4 more, P0 calls
    assert g.is_terminal(s) and s.bets == (13, 13)
    assert g.utility(s, 0) == 13.0  # K beats J, no pair


def test_fold_and_showdown_payoffs() -> None:
    g = LeducPoker()
    s = g.apply(g.apply(g.apply(g.initial_state(), (0, 2)), "r"), "f")
    assert g.utility(s, 0) == 1.0  # P0 bet, P1 folded: P0 wins P1's ante
    s = g.apply(g.apply(g.initial_state(), (0, 2)), "c")
    s = g.apply(g.apply(s, "c"), 0)  # public J pairs player 0's J
    s = g.apply(g.apply(s, "c"), "c")
    assert g.utility(s, 0) == 1.0  # pair beats higher card
    s = g.apply(g.apply(g.initial_state(), (1, 1)), "c")
    s = g.apply(g.apply(s, "c"), 0)
    s = g.apply(g.apply(s, "c"), "c")
    assert g.utility(s, 0) == 0.0  # split


def test_chance_probabilities() -> None:
    g = LeducPoker()
    outs = dict(g.chance_outcomes(g.initial_state()))
    assert outs[(0, 0)] == pytest.approx(1 / 15)
    assert outs[(0, 1)] == pytest.approx(2 / 15)
    s = g.apply(g.initial_state(), (0, 0))
    pub = dict(g.chance_outcomes(s._replace(rnd=1)))
    assert pub == {1: 0.5, 2: 0.5}  # both J's are in the players' hands


def test_cfr_plus_convergence() -> None:
    """Exploitability decreases with iterations; ~1.3e-2 at 100, <1e-3 at 1000 (measured)."""
    tree = compile_game(LeducPoker())  # solvers mutate their tree; never share one
    solver = CFR(tree, "cfr+")
    expl: dict[int, float] = {}

    def record(s: CFR, t: int) -> None:
        expl[t] = exploitability(s.tree, s.average_strategy())

    solver.run(1000, hooks=[record], hook_every=50)
    assert expl[50] > expl[200] > expl[1000]
    assert expl[100] < 0.05
    assert expl[1000] < 0.005
    strat = solver.average_strategy()
    assert strategy_value(tree, strat) == pytest.approx(-0.0856, abs=2e-3)


def test_vanilla_cfr_slower_than_cfr_plus() -> None:
    plus, vanilla = CFR(LeducPoker(), "cfr+"), CFR(LeducPoker(), "cfr")
    plus.run(300)
    vanilla.run(300)
    e_plus = exploitability(plus.tree, plus.average_strategy())
    e_van = exploitability(vanilla.tree, vanilla.average_strategy())
    assert e_plus < e_van
