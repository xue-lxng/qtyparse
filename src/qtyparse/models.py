"""Public result types."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class QuantityKind(StrEnum):
    """What is measured."""

    mass = "mass"
    volume = "volume"
    count = "count"  # type: ignore[assignment]  # shadows str.count


class Unit(StrEnum):
    """Units of normalized values, one per kind."""

    gram = "g"
    milliliter = "ml"
    piece = "pcs"


class ParseStatus(StrEnum):
    """Outcome of ``QuantityParser.parse_one``.

    Attributes:
        parsed: One value was accepted.
        not_found: The text has no quantity of the requested kind.
        ambiguous: Close candidates have different values.
        low_confidence: The best candidate is below the acceptance threshold.
    """

    parsed = "parsed"
    not_found = "not_found"
    ambiguous = "ambiguous"
    low_confidence = "low_confidence"


class Reason(StrEnum):
    """Why a candidate got its confidence.

    Attributes:
        adjacent_number_and_unit: No word or number stands between the number and the unit.
        nearby_number_and_unit: Another word or number stands between them.
        reversed_order: The unit comes first: ``грамм 400``.
        number_written_as_word: ``два литра``.
        number_in_range_or_fraction: ``0,5-1 л``, ``1/2 л`` or ``1½ л``.
        number_followed_by_word: ``кг 1 сорт``, where the number describes the next word.
        separated_by_punctuation: ``дом 5, г. Москва`` or ``100/кг``.
        possible_thousands_separator: ``1,000 g`` may be 1 or 1000 grams.
        possible_price: 500 in ``$1 500 kg``.
        possible_split_decimal: ``1, 5 л`` may be 1.5 liters, ``1,5,5 л`` is malformed.
        possible_year: ``2020 г.``
        unit_with_trailing_dot: ``0.5 л.``
        expected_dimension_match: The unit has the requested kind.
    """

    adjacent_number_and_unit = "adjacent_number_and_unit"
    nearby_number_and_unit = "nearby_number_and_unit"
    reversed_order = "reversed_order"
    number_written_as_word = "number_written_as_word"
    number_in_range_or_fraction = "number_in_range_or_fraction"
    number_followed_by_word = "number_followed_by_word"
    separated_by_punctuation = "separated_by_punctuation"
    possible_thousands_separator = "possible_thousands_separator"
    possible_price = "possible_price"
    possible_split_decimal = "possible_split_decimal"
    possible_year = "possible_year"
    unit_with_trailing_dot = "unit_with_trailing_dot"
    expected_dimension_match = "expected_dimension_match"


@dataclass(frozen=True, slots=True)
class NormalizedQuantity:
    """A quantity converted to grams, milliliters or pieces.

    Attributes:
        value: Amount in ``unit``.
        unit: Normalized unit.
        kind: What is measured.
        source_value: Number as written in the text.
        source_unit: Unit as written in the text, lowercase, without a trailing dot.
    """

    value: Decimal
    unit: Unit
    kind: QuantityKind
    source_value: Decimal
    source_unit: str


@dataclass(frozen=True, slots=True)
class QuantityCandidate:
    """A number and unit pair found in the text.

    Attributes:
        quantity: The normalized quantity.
        confidence: Heuristic score from 0 to 1, not a probability.
        value_token_index: Position of the number among the numbers and words of the text.
        unit_token_index: Position of the unit, counted the same way.
        reasons: What raised or lowered the confidence.
    """

    quantity: NormalizedQuantity
    confidence: Decimal
    value_token_index: int
    unit_token_index: int
    reasons: tuple[Reason, ...] = ()


@dataclass(frozen=True, slots=True)
class QuantityParseResult:
    """Result of ``QuantityParser.parse_one``.

    Attributes:
        status: Outcome of the parse.
        quantity: The accepted quantity, ``None`` unless ``status`` is ``parsed``.
        confidence: Confidence of the best candidate, 0 if there is none.
        candidates: All candidates of the requested kind, best first.
        warnings: Human-readable explanation when nothing was accepted.
    """

    status: ParseStatus
    quantity: NormalizedQuantity | None
    confidence: Decimal
    candidates: tuple[QuantityCandidate, ...] = ()
    warnings: tuple[str, ...] = ()
