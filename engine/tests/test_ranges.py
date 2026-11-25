import numpy as np
import pytest

from pokerengine.cards import parse_card, parse_cards
from pokerengine.ranges import (
    HAND_CLASSES,
    RangeError,
    class_combo_count,
    class_combos,
    class_index,
    classes_to_range,
    combo_str,
    filter_dead,
    grid_position,
    grid_to_range,
    hand_class,
    parse_range,
    range_percent,
    range_to_grid,
)


def n(text):
    return len(parse_range(text))


def test_basic_counts():
    assert n("AA") == 6
    assert n("AKs") == 4
    assert n("AKo") == 12
    assert n("AK") == 16
    assert n("AhKh") == 1
    assert n("random") == 1326


def test_plus_and_dash():
    assert n("TT+") == 5 * 6
    assert n("22-55") == 4 * 6
    assert n("55-22") == 4 * 6
    assert n("AQo+") == 2 * 12
    assert n("A5s-A2s") == 4 * 4
    assert n("A2s+") == 12 * 4
    assert n("KQo+") == 12
    assert n("T9s-65s") == 5 * 4
    assert n("KQ") == 16


def test_spec_example():
    combos = parse_range("TT+, AKs, AQo+, A5s-A2s, KQ, 22-55, AhKh")
    expected = 30 + 4 + 24 + 16 + 16 + 24
    # AhKh is already in AKs -> deduplicated
    assert len(combos) == expected
    assert len(set(combos)) == len(combos)
    assert combos == sorted(combos)


def test_specific_combo_and_ordering():
    (c,) = parse_range("KdAs")
    assert c == (parse_card("As"), parse_card("Kd"))
    assert combo_str(c) == "AsKd"
    assert parse_range("aks") == parse_range("AKs")
    assert parse_range("AA AKs,KK;QQ") == parse_range("AA, AKs, KK, QQ")


@pytest.mark.parametrize(
    "bad", ["", "  ", "XX", "AAs", "A", "AKx", "AsAs", "A5s-K2s", "A5s-A2o", "AA-KKs", "TT-", "12"]
)
def test_bad_ranges(bad):
    with pytest.raises(RangeError):
        parse_range(bad)


def test_classes():
    assert len(HAND_CLASSES) == 169
    assert len(set(HAND_CLASSES)) == 169
    assert HAND_CLASSES[0] == "AA" and HAND_CLASSES[168] == "22"
    assert sum(class_combo_count(c) for c in HAND_CLASSES) == 1326
    assert sum(len(class_combos(c)) for c in HAND_CLASSES) == 1326
    assert hand_class(*parse_cards("AsKs")) == "AKs"
    assert hand_class(*parse_cards("KdAs")) == "AKo"
    assert hand_class(*parse_cards("7c7d")) == "77"
    assert grid_position("AA") == (0, 0)
    assert grid_position("AKs") == (0, 1)  # suited above diagonal
    assert grid_position("AKo") == (1, 0)  # offsuit below
    assert class_index("22") == 168
    for lbl in HAND_CLASSES:
        for a, b in class_combos(lbl):
            assert hand_class(a, b) == lbl


def test_grid_roundtrip():
    combos = parse_range("TT+, AKs, A5s-A2s, KQo")
    grid = range_to_grid(combos)
    assert grid.shape == (13, 13)
    assert grid[0, 0] == 1.0 and grid[0, 1] == 1.0 and grid[1, 0] == 0.0
    assert classes_to_range(c for c in HAND_CLASSES if grid.reshape(169)[class_index(c)] == 1) == (
        combos
    )
    assert grid_to_range(grid) == combos
    partial = range_to_grid(parse_range("AhKh"))
    assert partial[0, 1] == 0.25
    assert grid_to_range(partial) == []
    assert np.isclose(range_percent(parse_range("random")), 100.0)


def test_filter_dead():
    combos = parse_range("AA")
    assert len(filter_dead(combos, "Ah")) == 3
    assert len(filter_dead(combos, "AhAs")) == 1
    assert len(filter_dead(combos, [])) == 6
    assert len(filter_dead(parse_range("AKs"), "Ac")) == 3
    assert filter_dead(parse_range("AA"), "AcAdAhAs") == []
