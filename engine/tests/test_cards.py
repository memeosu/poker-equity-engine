import pytest

from pokerengine.cards import (
    FULL_DECK,
    CardError,
    card_str,
    check_no_duplicates,
    deck,
    parse_card,
    parse_cards,
    rank_of,
    suit_of,
    to_cards,
)


def test_encoding():
    assert parse_card("2c") == 0
    assert parse_card("2s") == 3
    assert parse_card("As") == 51
    assert parse_card("Ac") == 48
    assert rank_of(51) == 12 and suit_of(51) == 3


def test_roundtrip_all_cards():
    assert sorted(parse_card(card_str(c)) for c in FULL_DECK) == list(range(52))
    assert len({card_str(c) for c in FULL_DECK}) == 52


def test_parse_cards_formats():
    assert parse_cards("AsKd") == [51, parse_card("Kd")]
    assert parse_cards("As Kd, Td") == parse_cards("AsKdTd")
    assert parse_cards("") == []
    assert parse_card("ah") == parse_card("Ah")


@pytest.mark.parametrize("bad", ["", "A", "Asd", "1s", "Ax", "Zs", "10s"])
def test_bad_card(bad):
    with pytest.raises(CardError):
        parse_card(bad)


def test_bad_cards_strings():
    with pytest.raises(CardError):
        parse_cards("AsK")
    with pytest.raises(CardError, match="duplicate"):
        parse_cards("AsAs")
    assert parse_cards("AsAs", allow_duplicates=True) == [51, 51]


def test_range_errors_and_duplicates():
    for bad in (52, -1, 1.5, True):
        with pytest.raises(CardError):
            card_str(bad)
    with pytest.raises(CardError):
        check_no_duplicates([1, 2, 1])


def test_to_cards_and_deck():
    assert to_cards(None) == []
    assert to_cards(["As", 3]) == [51, 3]
    assert len(deck()) == 52
    assert deck([0, 1]) == list(range(2, 52))
