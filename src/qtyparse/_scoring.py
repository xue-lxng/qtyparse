"""Heuristic confidence of a number and unit pair."""

from __future__ import annotations

from decimal import Decimal

from qtyparse._tokenizer import NumberToken, UnitToken
from qtyparse.models import QuantityKind, Reason

ADJACENT = Decimal("0.95")
NEARBY = Decimal("0.75")

REVERSED_PENALTY = Decimal("0.10")
WORD_PENALTY = Decimal("0.08")
RANGE_PENALTY = Decimal("0.20")  # 0.20 is enough to fall below the default threshold
FOLLOWED_BY_WORD_PENALTY = Decimal("0.10")  # comes on top of the reversed order
PUNCTUATION_PENALTY = Decimal("0.20")
THOUSANDS_PENALTY = Decimal("0.20")
YEAR_PENALTY = Decimal("0.20")
PRICE_PENALTY = Decimal("0.20")
SPLIT_DECIMAL_PENALTY = Decimal("0.20")
DOT_PENALTY = Decimal("0.03")
EXPECTED_KIND_BONUS = Decimal("0.05")


def score(
    number: NumberToken, unit: UnitToken, expected_kind: QuantityKind | None
) -> tuple[Decimal, tuple[Reason, ...]]:
    """Return the confidence of the pair and the reasons behind it."""
    if abs(number.index - unit.index) == 1:
        confidence = ADJACENT
        reasons = [Reason.adjacent_number_and_unit]
    else:
        confidence = NEARBY
        reasons = [Reason.nearby_number_and_unit]

    if unit.index < number.index:
        confidence -= REVERSED_PENALTY
        reasons.append(Reason.reversed_order)
        if number.describes_next_word:
            confidence -= FOLLOWED_BY_WORD_PENALTY
            reasons.append(Reason.number_followed_by_word)
    elif number.before_punctuation and unit.index == number.index + 1:
        confidence -= PUNCTUATION_PENALTY
        reasons.append(Reason.separated_by_punctuation)
    if number.is_word:
        confidence -= WORD_PENALTY
        reasons.append(Reason.number_written_as_word)
    if number.in_range:
        confidence -= RANGE_PENALTY
        reasons.append(Reason.number_in_range_or_fraction)
    # "1,250 кг" is a usual weight, "1,000 г" is more likely a kilogram.
    if number.maybe_thousands and unit.definition.multiplier < 1000:
        confidence -= THOUSANDS_PENALTY
        reasons.append(Reason.possible_thousands_separator)
    # "$1 500 kg" is hardly 500 kg, but "$10 500 g" is a price and a usual weight.
    if number.maybe_price and unit.definition.multiplier >= 1000:
        confidence -= PRICE_PENALTY
        reasons.append(Reason.possible_price)
    if number.maybe_split_decimal:
        confidence -= SPLIT_DECIMAL_PENALTY
        reasons.append(Reason.possible_split_decimal)
    if _is_year(number, unit):
        confidence -= YEAR_PENALTY
        reasons.append(Reason.possible_year)
    if unit.has_trailing_dot:
        confidence -= DOT_PENALTY
        reasons.append(Reason.unit_with_trailing_dot)
    if unit.definition.kind == expected_kind:
        confidence += EXPECTED_KIND_BONUS
        reasons.append(Reason.expected_dimension_match)
    return confidence, tuple(reasons)


def _is_year(number: NumberToken, unit: UnitToken) -> bool:
    """Whether ``г`` may mean a year. Multiples of 50 are common weights: ``2000 г``."""
    return (
        unit.text == "г"
        and unit.index == number.index + 1
        and 1900 <= number.value <= 2099
        and number.value % 50 != 0
        and number.value % 1 == 0
    )
