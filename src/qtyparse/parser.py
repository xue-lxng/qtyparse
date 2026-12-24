"""Pairs numbers with units and picks the result."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Context, Decimal, localcontext

from qtyparse._scoring import score
from qtyparse._tokenizer import NumberToken, Scan, UnitToken, scan
from qtyparse.languages import merge_vocabularies, resolve_languages
from qtyparse.languages.base import Language
from qtyparse.models import (
    NormalizedQuantity,
    ParseStatus,
    QuantityCandidate,
    QuantityKind,
    QuantityParseResult,
)

# Keeps results independent of the caller's decimal context.
_CONTEXT = Context(prec=28)


class QuantityParser:
    """Extracts mass, volume and count from product names.

    All enabled languages are matched in one pass, so a name may mix them.
    A parser keeps no state between calls and can be shared between threads.

    Attributes:
        languages: Enabled languages.
    """

    def __init__(self, languages: Iterable[str | Language] | None = None) -> None:
        """Create a parser.

        Args:
            languages: Language codes or ``Language`` objects. All built-in languages by default.

        Raises:
            ValueError: If a code is unknown, the list is empty, a word means different
                things in the chosen languages, or a language has a word or a value
                that can never give a correct result.
        """
        self.languages = resolve_languages(languages)
        self._units, self._numbers = merge_vocabularies(self.languages)

    def extract_all(
        self,
        text: str,
        *,
        expected_kind: QuantityKind | None = None,
        max_token_distance: int = 2,
    ) -> tuple[QuantityCandidate, ...]:
        """Return every plausible quantity, most confident first.

        Args:
            text: Product name.
            expected_kind: Return only this kind.
            max_token_distance: How far a number may be from its unit, in words and numbers.
                Large values are slow on long texts.

        Raises:
            ValueError: If ``max_token_distance`` is less than 1 or the kind is unknown.
        """
        if max_token_distance < 1:
            raise ValueError("max_token_distance must be at least 1")
        if expected_kind is not None:
            expected_kind = QuantityKind(expected_kind)

        candidates = []
        with localcontext(_CONTEXT):
            found = scan(text, self._units, self._numbers)
            distance = min(max_token_distance, found.token_count)
            unit_indexes = {unit.index for unit in found.units}
            for unit in found.units:
                if expected_kind is not None and unit.definition.kind != expected_kind:
                    continue
                for index in range(unit.index - distance, unit.index + distance + 1):
                    number = found.numbers.get(index)
                    if number is not None and _can_pair(number, unit, found, unit_indexes):
                        candidates.append(_make_candidate(number, unit, expected_kind))

            candidates.sort(
                key=lambda item: (-item.confidence, item.value_token_index, item.unit_token_index)
            )
        return tuple(candidates)

    def parse_one(
        self,
        text: str,
        *,
        expected_kind: QuantityKind,
        auto_accept_threshold: Decimal = Decimal("0.85"),
        ambiguity_delta: Decimal = Decimal("0.10"),
    ) -> QuantityParseResult:
        """Find the quantity of the requested kind.

        Args:
            text: Product name.
            expected_kind: Kind to look for.
            auto_accept_threshold: Lowest confidence that is accepted.
            ambiguity_delta: Candidates with different values and confidence this close
                to the best one make the result ambiguous.

        Raises:
            ValueError: If the kind is unknown.
        """
        expected_kind = QuantityKind(expected_kind)
        candidates = self.extract_all(text, expected_kind=expected_kind)
        if not candidates:
            return QuantityParseResult(
                status=ParseStatus.not_found,
                quantity=None,
                confidence=Decimal("0"),
                warnings=(f"No {expected_kind} quantity found",),
            )

        best = candidates[0]
        quantity = None
        warnings: tuple[str, ...] = ()
        with localcontext(_CONTEXT):
            is_ambiguous = any(
                candidate.quantity.value != best.quantity.value
                and best.confidence - candidate.confidence <= ambiguity_delta
                for candidate in candidates[1:]
            )
        if is_ambiguous:
            status = ParseStatus.ambiguous
            warnings = ("Several close candidates have different values",)
        elif best.confidence < auto_accept_threshold:
            status = ParseStatus.low_confidence
            warnings = ("Best candidate is below auto-accept threshold",)
        else:
            status = ParseStatus.parsed
            quantity = best.quantity
        return QuantityParseResult(status, quantity, best.confidence, candidates, warnings)


def _can_pair(number: NumberToken, unit: UnitToken, found: Scan, unit_indexes: set[int]) -> bool:
    if number.value <= 0:
        return False
    next_index = number.index + 1
    if next_index in unit_indexes and next_index != unit.index:
        return False
    if number.index < unit.index:
        return True

    # "г. Москва", "л. 3"
    if len(unit.text) == 1 and unit.has_trailing_dot:
        return False
    # "700г 1 категория"
    left = found.numbers.get(unit.index - 1)
    return left is None or left.value <= 0


def _make_candidate(
    number: NumberToken, unit: UnitToken, expected_kind: QuantityKind | None
) -> QuantityCandidate:
    confidence, reasons = score(number, unit, expected_kind)
    return QuantityCandidate(
        quantity=NormalizedQuantity(
            value=_strip_zeros(number.value * unit.definition.multiplier),
            unit=unit.definition.unit,
            kind=unit.definition.kind,
            source_value=number.value,
            source_unit=unit.text,
        ),
        confidence=confidence,
        value_token_index=number.index,
        unit_token_index=unit.index,
        reasons=reasons,
    )


def _strip_zeros(value: Decimal) -> Decimal:
    # normalize() alone turns 1000 into 1E+3.
    if value == value.to_integral_value():
        return value.quantize(Decimal("1"))
    return value.normalize()
