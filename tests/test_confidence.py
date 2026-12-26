from decimal import Decimal

import pytest

from qtyparse import (
    NormalizedQuantity,
    ParseStatus,
    QuantityCandidate,
    QuantityKind,
    QuantityParser,
    QuantityParseResult,
    Reason,
    Unit,
)
from tests.helpers import MASS, VOLUME, assert_parsed, assert_status

ADJACENT = Reason.adjacent_number_and_unit


@pytest.mark.parametrize(
    ("text", "kind", "confidence", "reasons"),
    [
        ("5 мл", None, "0.95", (ADJACENT,)),
        ("5 больших мл", None, "0.75", (Reason.nearby_number_and_unit,)),
        ("грамм 400", None, "0.85", (ADJACENT, Reason.reversed_order)),
        ("два литра", None, "0.87", (ADJACENT, Reason.number_written_as_word)),
        ("0,5-1 л", None, "0.75", (ADJACENT, Reason.number_in_range_or_fraction)),
        ("0.5 л.", None, "0.92", (ADJACENT, Reason.unit_with_trailing_dot)),
        ("1½ л", None, "0.75", (ADJACENT, Reason.number_in_range_or_fraction)),
        ("1,000 г", None, "0.75", (ADJACENT, Reason.possible_thousands_separator)),
        ("2020 г", None, "0.75", (ADJACENT, Reason.possible_year)),
        ("1, 5 мл", None, "0.75", (ADJACENT, Reason.possible_split_decimal)),
        ("$1 500 кг", None, "0.75", (ADJACENT, Reason.possible_price)),
        ("5, мл", None, "0.75", (ADJACENT, Reason.separated_by_punctuation)),
        (
            "грамм 1 сорт",
            None,
            "0.75",
            (ADJACENT, Reason.reversed_order, Reason.number_followed_by_word),
        ),
        ("5 мл", VOLUME, "1.00", (ADJACENT, Reason.expected_dimension_match)),
    ],
)
def test_confidence_and_reasons(
    parser: QuantityParser,
    text: str,
    kind: QuantityKind | None,
    confidence: str,
    reasons: tuple[Reason, ...],
) -> None:
    best = parser.extract_all(text, expected_kind=kind)[0]
    assert (best.confidence, best.reasons) == (Decimal(confidence), reasons)


def test_default_threshold(parser: QuantityParser) -> None:
    assert_status(parser, "грамм два", MASS, ParseStatus.low_confidence)  # 0.82
    assert_parsed(parser, "гр. 400", MASS, "400")  # 0.87


def test_default_ambiguity_delta(parser: QuantityParser) -> None:
    assert_status(parser, "250 г, грамм 400", MASS, ParseStatus.ambiguous)  # 1.00 and 0.90
    assert_parsed(parser, "250 г, гр. 400", MASS, "250")  # 1.00 and 0.87


@pytest.mark.parametrize(
    ("text", "threshold", "status"),
    [
        ("250-300 г", "0", ParseStatus.parsed),
        ("два кг", "0.95", ParseStatus.low_confidence),  # 0.92
        ("5 г", "1.00", ParseStatus.parsed),  # exactly 1.00
    ],
)
def test_custom_threshold(
    parser: QuantityParser, text: str, threshold: str, status: ParseStatus
) -> None:
    result = parser.parse_one(text, expected_kind=MASS, auto_accept_threshold=Decimal(threshold))
    assert result.status is status


@pytest.mark.parametrize(
    ("delta", "status"),
    [("0.09", ParseStatus.parsed), ("0.10", ParseStatus.ambiguous)],
)
def test_custom_ambiguity_delta(parser: QuantityParser, delta: str, status: ParseStatus) -> None:
    result = parser.parse_one(
        "250 г, грамм 400",  # 1.00 and 0.90
        expected_kind=MASS,
        ambiguity_delta=Decimal(delta),
    )
    assert result.status is status


def test_wider_ambiguity_delta(parser: QuantityParser) -> None:
    text = "250 г, гр. 400"  # 1.00 and 0.87
    result = parser.parse_one(text, expected_kind=MASS, ambiguity_delta=Decimal("0.13"))
    assert result.status is ParseStatus.ambiguous


def test_equal_candidates_keep_text_order(parser: QuantityParser) -> None:
    candidates = parser.extract_all("250 г + 100 г")
    assert [candidate.quantity.value for candidate in candidates] == [250, 100]


def test_full_result(parser: QuantityParser) -> None:
    quantity = NormalizedQuantity(
        value=Decimal(1500),
        unit=Unit.milliliter,
        kind=VOLUME,
        source_value=Decimal("1.5"),
        source_unit="л",
    )
    candidate = QuantityCandidate(
        quantity=quantity,
        confidence=Decimal("0.97"),
        value_token_index=1,
        unit_token_index=2,
        reasons=(ADJACENT, Reason.unit_with_trailing_dot, Reason.expected_dimension_match),
    )
    assert parser.parse_one("Сок 1,5 Л.", expected_kind=VOLUME) == QuantityParseResult(
        status=ParseStatus.parsed,
        quantity=quantity,
        confidence=Decimal("0.97"),
        candidates=(candidate,),
    )


@pytest.mark.parametrize(
    ("text", "candidates", "warning"),
    [
        ("молоко", 0, "No mass quantity found"),
        ("250 г + 100 г", 2, "Several close candidates have different values"),
        ("1/2 кг", 2, "Best candidate is below auto-accept threshold"),
    ],
)
def test_rejected_result_explains_itself(
    parser: QuantityParser, text: str, candidates: int, warning: str
) -> None:
    result = parser.parse_one(text, expected_kind=MASS)
    assert len(result.candidates) == candidates
    assert result.warnings == (warning,)
