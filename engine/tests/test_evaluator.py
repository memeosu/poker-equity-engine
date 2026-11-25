import random

import numpy as np
import pytest

from pokerengine.cards import CardError, parse_cards
from pokerengine.evaluator import (
    CATEGORY_NAMES,
    NUM_RANKS,
    RANK_TO_CATEGORY,
    evaluate,
    evaluate_batch,
    evaluate_str,
    hand_category,
)

E = evaluate_str


def cat(s):
    return hand_category(E(s))


def test_categories():
    assert cat("AsKsQsJsTs") == "Straight Flush"
    assert cat("9h8h7h6h5h") == "Straight Flush"
    assert cat("AsAdAhAcKd") == "Four of a Kind"
    assert cat("KsKdKhQcQd") == "Full House"
    assert cat("As9s7s5s3s") == "Flush"
    assert cat("9s8d7c6h5s") == "Straight"
    assert cat("QsQdQh9c2d") == "Three of a Kind"
    assert cat("QsQd9h9c2d") == "Two Pair"
    assert cat("QsQd9h8c2d") == "Pair"
    assert cat("AsKd9h8c2d") == "High Card"


def test_ordering_across_categories():
    ladder = [
        "AsKd9h8c2d",
        "2sKd9h8c2d",
        "3s3d9h9c2d",
        "4s4d4h9c2d",
        "As2d3h4c5d",
        "7s5s4s3s2s",
        "2s2d2h3c3d",
        "2s2d2h2c3d",
        "2s3s4s5s6s",
    ]
    ranks = [E(h) for h in ladder]
    assert ranks == sorted(ranks) and len(set(ranks)) == len(ranks)
    assert [hand_category(r) for r in ranks] == [
        "High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush",
        "Full House", "Four of a Kind", "Straight Flush",
    ]  # fmt: skip


def test_wheel():
    wheel = E("As2d3h4c5d")
    assert cat("As2d3h4c5d") == "Straight"
    assert wheel < E("2s3d4h5c6d")  # six-high beats wheel
    assert wheel > E("KsQdJhTc8d")
    assert E("As2d3h4c5d") == E("Ad2s3c4h5s")
    assert E("2s3d4h5c6d") < E("Ts9d8h7c6d") < E("AsKdQhJcTd")


def test_steel_wheel():
    sw = E("As2s3s4s5s")
    assert hand_category(sw) == "Straight Flush"
    assert sw < E("2s3s4s5s6s")
    assert sw > E("AsAdAhAcKd")
    assert E("AsKsQsJsTs") == NUM_RANKS - 1  # royal flush is the best hand
    # wheel inside 7 cards, with an extra ace that must not matter
    assert cat("As2d3h4c5dKsKd") == "Straight"
    assert E("As2d3h4c5dKsQd") == E("As2d3h4c5dJsTd")


def test_kickers_and_ties():
    assert E("AsAdKh5c2d") > E("AsAdQhJcTd")
    assert E("AsAdKh5c2d") > E("AsAdKh4c3d")
    assert E("AsAdKh5c2d") == E("AhAcKd5s2c")
    assert E("KsKd9h9cAd") > E("KsKd9h9c2d")  # two pair kicker
    assert E("KsKdQhQcAd") > E("KsKdJhJcAd")  # top-pair ordering
    assert E("AsKdQhJc9d") == E("AcKhQdJs9h")  # suits irrelevant (non flush)
    assert E("AsAdAhKcQd") > E("KsKdKhAcQd")  # trips rank
    assert E("AsAdAhKcKd") > E("KsKdKhAcAd")  # boat: trips rank first


def test_flush_beats_straight_and_lower_boat():
    assert E("2s4s6s8sTs") > E("9s8d7c6h5s")
    assert E("2s4s6s8sTs") < E("2s2d2h3c3d")
    assert E("AsKs9s5s2s") > E("QsJs9s5s2s")


def test_seven_card_selection():
    # flush + straight available: flush wins
    assert cat("2s5s9sKsAs3d4d") == "Flush"
    # straight flush hidden among seven
    assert cat("9h8h7h6h5hAsAd") == "Straight Flush"
    # six suited cards take the top five
    assert E("AsKs9s7s5s2s3d") == E("AsKs9s7s5s2dKd")
    # quads with a pair and trips available: kicker is best remaining card
    assert E("7s7d7h7cAsAdAh") == E("7s7d7h7cAsKd2h")
    assert cat("7s7d7h7cAsAdAh") == "Four of a Kind"
    # two trips make a full house
    assert cat("7s7d7hKcKsKd2h") == "Full House"
    # three pairs: best two, best kicker among the rest
    assert E("AsAdKhKcQsQd2h") == E("AsAdKhKcQs3d2h")
    assert E("AsAdKhKc2s2d9h") == E("AsAdKhKc9s3d4h")
    # board plays
    assert E("AsKdQhJsTd2c3c") == E("AsKdQhJsTd9c8c")


def test_five_six_seven_agree():
    rng = random.Random(7)
    for _ in range(2000):
        cards = rng.sample(range(52), 7)
        best = max(evaluate(list(c)) for c in __import__("itertools").combinations(cards, 5))
        assert evaluate(cards) == best
        six = cards[:6]
        best6 = max(evaluate(list(c)) for c in __import__("itertools").combinations(six, 5))
        assert evaluate(six) == best6


def test_batch_matches_scalar():
    rng = np.random.default_rng(3)
    for k in (5, 6, 7):
        arr = np.argsort(rng.random((3000, 52)), axis=1)[:, :k]
        got = evaluate_batch(arr.astype(np.uint8), check=True)
        want = [evaluate([int(x) for x in row]) for row in arr]
        assert got.tolist() == want


def test_errors():
    with pytest.raises(CardError):
        evaluate([0, 1, 2, 3])
    with pytest.raises(CardError):
        evaluate(list(range(8)))
    with pytest.raises(CardError):
        evaluate([0, 0, 1, 2, 3])
    with pytest.raises(CardError):
        evaluate([-1, 1, 2, 3, 4])
    with pytest.raises(CardError):
        evaluate([60, 1, 2, 3, 4])
    with pytest.raises(CardError):
        evaluate_batch(np.zeros((2, 5), dtype=np.uint8), check=True)
    with pytest.raises(CardError):
        evaluate_batch(np.zeros((2, 4), dtype=np.uint8))


def test_rank_space():
    assert NUM_RANKS == 7462
    assert len(CATEGORY_NAMES) == 9
    # category sizes of distinct 5-card classes
    counts = np.bincount(RANK_TO_CATEGORY, minlength=9).tolist()
    assert counts == [1277, 2860, 858, 858, 10, 1277, 156, 156, 10]


FIVE_CARD_COUNTS = {
    "Straight Flush": 40,
    "Four of a Kind": 624,
    "Full House": 3744,
    "Flush": 5108,
    "Straight": 10200,
    "Three of a Kind": 54912,
    "Two Pair": 123552,
    "Pair": 1098240,
    "High Card": 1302540,
}
SEVEN_CARD_COUNTS = {
    "Straight Flush": 41584,
    "Four of a Kind": 224848,
    "Full House": 3473184,
    "Flush": 4047644,
    "Straight": 6180020,
    "Three of a Kind": 6461620,
    "Two Pair": 31433400,
    "Pair": 58627800,
    "High Card": 23294460,
}


def _combos(n, k):
    from pokerengine.equity import _combinations

    return _combinations(n, k)


def test_exhaustive_five_card_counts():
    combos = _combos(52, 5)
    assert len(combos) == 2_598_960
    total = np.zeros(9, dtype=np.int64)
    for i in range(0, len(combos), 500_000):
        r = evaluate_batch(combos[i : i + 500_000])
        total += np.bincount(RANK_TO_CATEGORY[r], minlength=9)
    got = {CATEGORY_NAMES[i]: int(total[i]) for i in range(9)}
    assert got == FIVE_CARD_COUNTS


@pytest.mark.slow
def test_exhaustive_seven_card_counts():
    total = np.zeros(9, dtype=np.int64)
    # enumerate all 7-subsets by their 2 smallest cards (a < b) and 5 larger cards
    for a in range(46):
        for b in range(a + 1, 47):
            m = 51 - b
            rest = _combos(m, 5) + np.uint8(b + 1)
            n = len(rest)
            for i in range(0, n, 1_000_000):
                chunk = rest[i : i + 1_000_000]
                arr = np.empty((len(chunk), 7), dtype=np.uint8)
                arr[:, 0], arr[:, 1], arr[:, 2:] = a, b, chunk
                total += np.bincount(RANK_TO_CATEGORY[evaluate_batch(arr)], minlength=9)
    got = {CATEGORY_NAMES[i]: int(total[i]) for i in range(9)}
    assert sum(got.values()) == 133_784_560
    assert got == SEVEN_CARD_COUNTS


def test_parse_cards_helper_used():
    assert evaluate(parse_cards("AsKsQsJsTs")) == NUM_RANKS - 1
