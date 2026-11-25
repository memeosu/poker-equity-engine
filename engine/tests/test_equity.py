import itertools

import pytest

from pokerengine.cards import CardError, parse_cards
from pokerengine.equity import _combinations, equity
from pokerengine.evaluator import evaluate
from pokerengine.ranges import RangeError


def test_combinations_helper():
    assert _combinations(5, 3).tolist() == [list(c) for c in itertools.combinations(range(5), 3)]
    assert _combinations(6, 0).shape == (1, 0)
    assert len(_combinations(48, 5)) == 1_712_304


def test_aa_vs_kk_specific_suits_exact():
    r = equity(["AcAd", "KhKs"])
    assert r.method == "exact" and r.samples == 1_712_304
    assert r.equity[0] == pytest.approx(0.8126, abs=2e-4)  # cross-checked independently
    assert sum(r.equity) == pytest.approx(1.0)
    assert r.stderr == (0.0, 0.0)
    assert r.win[0] + r.tie[0] + r.win[1] == pytest.approx(1.0)
    mc = equity(["AcAd", "KhKs"], method="montecarlo", iterations=200_000, seed=11)
    assert abs(mc.equity[0] - r.equity[0]) < 3 * mc.stderr[0]


def test_aa_vs_kk_shared_suits_blocks_flushes():
    r = equity(["AsAh", "KsKh"])
    assert r.equity[0] == pytest.approx(0.8264, abs=2e-4)
    assert r.equity[0] > equity(["AcAd", "KhKs"]).equity[0]


def test_aa_vs_kk_range_matches_known_value():
    # all suit combinations: the widely quoted ~81.9% for AA vs KK
    r = equity(["AA", "KK"], method="montecarlo", iterations=400_000, seed=5)
    assert r.method == "montecarlo"
    assert abs(r.equity[0] - 0.819) < 0.005
    assert abs(r.equity[0] - 0.8199) < 3 * r.stderr[0] + 0.001


def test_akS_vs_qq():
    r = equity(["AhKh", "QcQd"])
    assert 0.455 < r.equity[0] < 0.470
    assert r.equity[1] == pytest.approx(1 - r.equity[0])
    assert r.tie[0] == r.tie[1]
    mc = equity(["AhKh", "QcQd"], method="montecarlo", iterations=200_000, seed=1)
    assert abs(mc.equity[0] - r.equity[0]) < 3 * mc.stderr[0]


def test_monte_carlo_reproducible_and_seed_matters():
    a = equity(["AsKs", "QdQh"], method="montecarlo", iterations=20_000, seed=42)
    b = equity(["AsKs", "QdQh"], method="montecarlo", iterations=20_000, seed=42)
    c = equity(["AsKs", "QdQh"], method="montecarlo", iterations=20_000, seed=43)
    assert a == b
    assert a.equity != c.equity
    assert a.samples == 20_000 and a.stderr[0] > 0


def test_flop_exact():
    # AsKs vs QdQh on Jd7c2h: hand-checked by independent brute force below
    r = equity(["AsKs", "QdQh"], board="Jd7c2h")
    assert r.method == "exact" and r.samples == 990  # C(45, 2)
    hero, vil = parse_cards("AsKs"), parse_cards("QdQh")
    board = parse_cards("Jd7c2h")
    rest = [c for c in range(52) if c not in hero + vil + board]
    score = 0.0
    for x, y in itertools.combinations(rest, 2):
        a, b = evaluate(hero + board + [x, y]), evaluate(vil + board + [x, y])
        score += 1.0 if a > b else (0.5 if a == b else 0.0)
    assert r.equity[0] == pytest.approx(score / 990)


def test_turn_exact_known_outs():
    # trip aces vs two pair on the turn: villain needs a 7 or 2 for a boat
    r = equity(["AsAd", "7c2d"], board="Ah7h2s9d")
    assert r.samples == 44
    assert r.equity[0] > 0.9


def test_three_way_exact():
    r = equity(["AsAh", "KsKh", "7d7c"])
    assert r.method == "exact" and r.samples == 1_370_754  # C(46, 5)
    assert sum(r.equity) == pytest.approx(1.0)
    assert 0.63 < r.equity[0] < 0.66
    assert sum(r.win) + sum(r.tie) >= 1.0 - 1e-12  # every outcome has a winner


def test_board_complete():
    r = equity(["AsKs", "QdQh"], board="AdKdQcJs2h")  # AK two pair vs set of queens
    assert r.samples == 1 and r.equity == (0.0, 1.0)
    t = equity(["AsKs", "AdKd"], board="2c3c9hJsQh")  # identical hands: split
    assert t.equity == (0.5, 0.5) and t.tie == (1.0, 1.0) and t.win == (0.0, 0.0)
    b = equity(["AsKs", "2d3d", "7c7d"], board="AhKhQhJhTh")  # board royal: 3-way split
    assert all(abs(x - 1 / 3) < 1e-12 for x in b.equity)


def test_ties_split_partial():
    r = equity(["AsKd", "AcKh"], board="2c7d9s")
    assert r.equity[0] == pytest.approx(0.5, abs=0.02)
    assert r.equity[0] + r.equity[1] == pytest.approx(1.0)
    assert r.tie[0] > 0.9  # almost always a chop


def test_dead_cards_change_result():
    base = equity(["AhKh", "QcQd"])
    dead = equity(["AhKh", "QcQd"], dead="2h3h4h5h")  # removes flush-completing hearts
    assert dead.equity[0] < base.equity[0]
    assert dead.samples < base.samples


def test_range_vs_range_card_removal_exact():
    # AA vs AA: each combo can only face the one disjoint combo (e.g. AcAd vs AhAs)
    r = equity(["AA", "AA"], board="2c7d9sJhQc", method="exact")
    assert r.equity == (0.5, 0.5)
    # joint count: ordered pairs of disjoint AA combos = 6 combos * 1 disjoint partner = 6
    assert r.samples == 6


def test_range_vs_hand_flop_exact_matches_weighted_hands():
    rng = equity(["AKs", "QQ"], board="Jd7c2h", method="exact")
    # uniform over joint (suited AK combo, QQ combo) pairs, none blocked except Qd/Qh? board
    # has Jd only, so check against averaging single-hand results weighted by joint counts
    total = 0.0
    n = 0
    from pokerengine.ranges import parse_range

    for ak in parse_range("AKs"):
        for q in parse_range("QQ"):
            if set(ak) & set(q):
                continue
            from pokerengine.cards import card_str

            h1, h2 = "".join(map(card_str, ak)), "".join(map(card_str, q))
            res = equity([h1, h2], board="Jd7c2h")
            total += res.equity[0]
            n += 1
    assert n == 24
    assert rng.equity[0] == pytest.approx(total / n)
    assert rng.samples == n * 990


def test_range_vs_range_montecarlo_close_to_known():
    # {AA,KK,QQ} vs {AKs}: sanity, and auto picks Monte Carlo for large work
    r = equity(["TT+, AKs, AQs", "22-99, ATs+, KQs"], seed=3, iterations=50_000)
    assert r.method == "montecarlo"
    assert 0.70 < r.equity[0] < 0.78
    assert sum(r.equity) == pytest.approx(1.0)
    r2 = equity(["TT+, AKs, AQs", "22-99, ATs+, KQs"], seed=3, iterations=50_000)
    assert r == r2


def test_range_vs_range_mc_agrees_with_exact_on_flop():
    ranges = ["QQ+, AKs", "JJ-77, AQs"]
    ex = equity(ranges, board="Td5c2d", method="exact")
    mc = equity(ranges, board="Td5c2d", method="montecarlo", iterations=200_000, seed=9)
    assert ex.method == "exact"
    assert abs(mc.equity[0] - ex.equity[0]) < 3.5 * mc.stderr[0]


def test_auto_method_selection():
    assert equity(["AsKs", "QdQh"]).method == "exact"
    assert equity(["AsKs", "QdQh"], exact_limit=10, iterations=2000, seed=1).method == "montecarlo"
    assert equity(["AsKs", "QdQh"], method="exact", board="Jd7c2h").method == "exact"


def test_input_errors():
    with pytest.raises(ValueError):
        equity(["AsKs"])
    with pytest.raises(CardError):
        equity(["AsKs", "AsQd"])
    with pytest.raises(CardError):
        equity(["AsKs", "QdQh"], board="As7c2h")
    with pytest.raises(ValueError):
        equity(["AsKs", "QdQh"], board="As")
    with pytest.raises(ValueError):
        equity(["AsKs", "QdQh"], method="bogus")
    with pytest.raises(ValueError):
        equity(["AA", "AhAs"], board="AcAd2c")  # no valid hands left for player 1
    with pytest.raises(RangeError):
        equity(["AsKs", "ZZ"])
    with pytest.raises(ValueError):
        equity(["AsKs", "QdQh"], method="montecarlo", iterations=0)


def test_tuple_inputs_and_dict():
    r = equity([(51, 47), [parse_cards("QdQh")[0], parse_cards("QdQh")[1]]], board=[0, 4, 8])
    assert r.method == "exact"
    d = r.as_dict()
    assert d["method"] == "exact" and len(d["equity"]) == 2 and d["board"] == ["2c", "3c", "4c"]
