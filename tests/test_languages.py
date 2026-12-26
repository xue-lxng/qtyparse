from decimal import Decimal
from typing import Any

import pytest

from qtyparse import Language, ParseStatus, QuantityKind, QuantityParser, Unit, UnitDef
from qtyparse.languages import LANGUAGES
from tests.helpers import COUNT, MASS, VOLUME, assert_parsed, assert_status

PIECE = UnitDef(COUNT, Unit.piece, Decimal(1))


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Сүт Milk Молоко 1 л", VOLUME, "1000"),
        ("Жұмыртқа Eggs 10 дана / 600 g", COUNT, "10"),
        ("Жұмыртқа Eggs 10 дана / 600 g", MASS, "600"),
        ("екі liters", VOLUME, "2000"),
    ],
)
def test_mixed_languages(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("code", "text"), [("ru", "Ұн 2 келі"), ("ru", "Rice 5 kg"), ("en", "Мука 2 кг")]
)
def test_other_languages_are_ignored(code: str, text: str) -> None:
    assert_status(QuantityParser([code]), text, MASS, ParseStatus.not_found)


@pytest.mark.parametrize(("text", "kind"), [("5 глық", MASS), ("5 лдік", VOLUME)])
def test_suffixes_are_not_added_to_one_letter_units(
    parser: QuantityParser, text: str, kind: QuantityKind
) -> None:
    assert_status(parser, text, kind, ParseStatus.not_found)


def test_single_language_without_a_list() -> None:
    assert_parsed(QuantityParser("kk"), "Ұн 2 келі", MASS, "2000")


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Eier 6 Stück", COUNT, "6"),
        ("zwölf STÜCK", COUNT, "12"),
        ("Mehl 1 kg", MASS, "1000"),
    ],
)
def test_custom_language(text: str, kind: QuantityKind, expected: str) -> None:
    german = Language(code="de", units={"Stück": PIECE}, numbers={"zwölf": Decimal(12)})
    assert_parsed(QuantityParser([german, "en"]), text, kind, expected)


def test_abbreviation_can_be_both_unit_and_number() -> None:
    language = Language(
        code="xx", units={"doz": PIECE, "pcs": PIECE}, numbers={"doz.": Decimal(12)}
    )
    assert_parsed(QuantityParser([language]), "doz. pcs", COUNT, "12")


@pytest.mark.parametrize(
    ("other", "message"),
    [
        (Language(code="xx", units={"г": PIECE}), "'г'.*'xx'.*another meaning"),
        (
            Language(code="xx", units={}, numbers={"два": Decimal(3)}),
            "'два'.*'xx'.*another meaning",
        ),
        (Language(code="xx", units={}, numbers={"кг": Decimal(3)}), "both units and numbers: кг"),
    ],
    ids=["unit", "number", "unit and number"],
)
def test_conflicting_words_are_rejected(other: Language, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        QuantityParser(["ru", other])


def test_unknown_language() -> None:
    with pytest.raises(ValueError, match=f"'unknown'.*{', '.join(LANGUAGES)}"):
        QuantityParser(["unknown"])


def test_empty_language_list() -> None:
    with pytest.raises(ValueError, match="At least one"):
        QuantityParser([])


@pytest.mark.parametrize("word", ["", "stk.", "fl oz", "m3", " kg", "m²", "л-лік"])
def test_unit_that_can_never_match_is_rejected(word: str) -> None:
    with pytest.raises(ValueError, match=r"'xx'.*single word of letters"):
        QuantityParser([Language(code="xx", units={word: PIECE})])


def test_unit_suffix_that_can_never_match_is_rejected() -> None:
    language = Language(code="xx", units={"stk": PIECE}, unit_suffixes=("-er",))
    with pytest.raises(ValueError, match=r"'stk-er'.*'xx'.*single word of letters"):
        QuantityParser([language])


@pytest.mark.parametrize("word", ["", "twenty one", "x2", "doz.."])
def test_number_that_can_never_match_is_rejected(word: str) -> None:
    with pytest.raises(ValueError, match=r"'xx'.*single word of letters"):
        QuantityParser([Language(code="xx", units={"stk": PIECE}, numbers={word: Decimal(1)})])


@pytest.mark.parametrize("multiplier", ["0", "-1", "NaN", "sNaN", "Infinity"])
def test_impossible_multiplier_is_rejected(multiplier: str) -> None:
    unit = UnitDef(COUNT, Unit.piece, Decimal(multiplier))
    with pytest.raises(ValueError, match=r"'stk'.*'xx'.*positive finite"):
        QuantityParser([Language(code="xx", units={"stk": unit})])


@pytest.mark.parametrize("value", ["-1", "NaN", "Infinity"])
def test_impossible_number_value_is_rejected(value: str) -> None:
    language = Language(code="xx", units={"stk": PIECE}, numbers={"many": Decimal(value)})
    with pytest.raises(ValueError, match=r"'many'.*'xx'.*non-negative finite"):
        QuantityParser([language])


@pytest.mark.parametrize("multiplier", [0.5, 1, True, "1", None])
def test_multiplier_of_a_wrong_type_is_rejected(multiplier: Any) -> None:
    unit = UnitDef(COUNT, Unit.piece, multiplier)
    with pytest.raises(ValueError, match=r"'stk'.*'xx'.*Decimal"):
        QuantityParser([Language(code="xx", units={"stk": unit})])


@pytest.mark.parametrize("value", [0.5, 1, True, "1", None])
def test_number_value_of_a_wrong_type_is_rejected(value: Any) -> None:
    language = Language(code="xx", units={"stk": PIECE}, numbers={"many": value})
    with pytest.raises(ValueError, match=r"'many'.*'xx'.*Decimal"):
        QuantityParser([language])


@pytest.mark.parametrize("value", ["1000000001", "1e25", "1e999999"])
def test_too_large_values_are_rejected(value: str) -> None:
    unit = UnitDef(COUNT, Unit.piece, Decimal(value))
    with pytest.raises(ValueError, match=r"'stk'.*'xx'.*up to 1000000000"):
        QuantityParser([Language(code="xx", units={"stk": unit})])
    language = Language(code="xx", units={"stk": PIECE}, numbers={"many": Decimal(value)})
    with pytest.raises(ValueError, match=r"'many'.*'xx'.*up to 1000000000"):
        QuantityParser([language])


def test_largest_allowed_values_give_an_exact_result() -> None:
    largest = Decimal(1_000_000_000)
    unit = UnitDef(COUNT, Unit.piece, largest)
    parser = QuantityParser([Language(code="xx", units={"stk": unit}, numbers={"many": largest})])
    assert_parsed(parser, "many stk", COUNT, "1000000000000000000")
    assert_parsed(parser, "999999999 stk", COUNT, "999999999000000000")
