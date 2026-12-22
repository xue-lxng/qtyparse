"""Heuristic confidence of a number and unit pair."""

from __future__ import annotations

from decimal import Decimal

from qtyparse._tokenizer import NumberToken, UnitToken
from qtyparse.models import QuantityKind, Reason

ADJACENT = Decimal("0.95")
NEARBY = Decimal("0.75")

REVERSED_PENALTY = Decimal("0.10")
WORD_PENALTY = Decimal("0.08")
RANGE_PENALTY = Decimal("0.20")  # keeps ranges below the default threshold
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
    if number.is_word:
        confidence -= WORD_PENALTY
        reasons.append(Reason.number_written_as_word)
    if number.in_range:
        confidence -= RANGE_PENALTY
        reasons.append(Reason.number_in_range_or_fraction)
    if unit.has_trailing_dot:
        confidence -= DOT_PENALTY
        reasons.append(Reason.unit_with_trailing_dot)
    if unit.definition.kind == expected_kind:
        confidence += EXPECTED_KIND_BONUS
        reasons.append(Reason.expected_dimension_match)
    return confidence, tuple(reasons)
