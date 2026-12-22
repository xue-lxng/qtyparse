"""Rule-based engine. It knows no words of any particular language."""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable

from qtyparse.languages.base import Language
from qtyparse.languages import merge_vocabularies, resolve_languages
from qtyparse.models import (
    NormalizedQuantity,
    ParseStatus,
    QuantityCandidate,
    QuantityKind,
    QuantityParseResult,
    Reason,
    Unit,
)


@dataclass(frozen=True, slots=True)
class _Token:
    text: str
    index: int
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class _NumberToken:
    value: Decimal
    index: int
    source: str  # digit | word
    in_range: bool = False  # part of "0,5-1" or "1/2"


@dataclass(frozen=True, slots=True)
class _UnitToken:
    raw_unit: str
    kind: QuantityKind
    target_unit: Unit
    multiplier: Decimal
    index: int
    has_trailing_dot: bool


class QuantityParser:
    """Extracts mass, volume and count quantities from loosely formatted product names.

    Words are supplied by languages (see ``qtyparse.languages``); all enabled
    languages are matched in one pass, so mixed-language names work.

    This parser is intentionally rule-based and conservative. Its confidence is a
    heuristic score, not a calibrated probability. Use ParseStatus and the reasons
    field to decide whether a value may be saved automatically.
    """

    # Words are runs of letters of any script: a partial alphabet would split
    # "гүл" into "г" and "л" and read "5 гүл" (5 flowers) as 5 grams.
    #
    # The first alternative keeps digit groups ("1 500") as one number, but
    # only with a non-breaking or narrow no-break space. A regular space is not
    # a group separator: in product names "сорт 2 700 г" or "№4 400гр" is a
    # grade/number followed by the weight (22 of 22 cases in szpt_dataset.csv).
    TOKEN_PATTERN = re.compile(
        r"(?<!\d)\d{1,3}(?:[  ]\d{3}(?!\d))+(?:[.,]\d+)?"
        r"|\d+(?:[.,]\d+)?"
        r"|[^\W\d_²³¹¼-¾]+\.?",
    )
    DIGIT_GROUP_SEPARATORS = str.maketrans("", "", "  ")
    RANGE_SEPARATORS = frozenset({"-", "–", "—", "/"})
    RANGE_PENALTY = Decimal("0.20")
    LABEL_PREFIXES = frozenset({"#", "№"})

    # Longer digit runs are article numbers or barcodes, not quantities; the
    # limits also keep every product within Decimal's default 28-digit precision.
    MAX_INTEGER_DIGITS = 9
    MAX_FRACTION_DIGITS = 6

    def __init__(self, languages: Iterable[str | Language] | None = None) -> None:
        """Use the given languages (codes or ``Language`` objects); all built-in ones by default."""
        self.languages = resolve_languages(languages)
        self._units, self._numbers = merge_vocabularies(self.languages)

    def extract_all(
            self,
            text: str,
            *,
            expected_kind: QuantityKind | None = None,
            max_token_distance: int = 2,
    ) -> tuple[QuantityCandidate, ...]:
        """Return every plausible number-unit pair, ordered by confidence.

        A pair with reversed order (for example, ``грамм 400``) is accepted with
        a small confidence penalty, except for single-letter units such as ``г.``
        or ``л.`` written with a dot, which are too often ordinary abbreviations
        (``г. Москва``, ``л. 3``); ``Вес, г: 400`` is still accepted. Reversed
        order is also skipped when the unit already has a number on its left
        (``700г 1 категория``). A number directly followed by a unit is bound
        to that unit and is not paired with others. Labels such as ``№4`` or
        ``#1`` are never quantities. Numbers from a range or fraction (``0,5-1 л``, ``1/2 л``)
        are penalized below the default auto-accept threshold. Candidate
        generation does not resolve which quantity is the product's main
        attribute.
        """
        if max_token_distance < 1:
            raise ValueError("max_token_distance must be at least 1")

        tokens = self._tokenize(text)
        numbers_by_index = {
            number.index: number for number in self._extract_numbers(tokens, text)
        }
        units = self._extract_units(tokens)
        unit_indexes = {unit.index for unit in units}
        max_token_distance = min(max_token_distance, len(tokens))
        offsets = [
            offset
            for offset in range(-max_token_distance, max_token_distance + 1)
            if offset != 0
        ]

        candidates: list[QuantityCandidate] = []
        for unit in units:
            if expected_kind is not None and unit.kind != expected_kind:
                continue

            nearby_numbers = (
                numbers_by_index[unit.index + offset]
                for offset in offsets
                if unit.index + offset in numbers_by_index
            )
            for number in nearby_numbers:
                if number.value <= 0:
                    continue
                own_unit_index = number.index + 1
                if own_unit_index in unit_indexes and own_unit_index != unit.index:
                    continue
                if unit.index < number.index:
                    is_dotted_single_letter = len(unit.raw_unit) == 1 and unit.has_trailing_dot
                    # "700г 1 категория", "700г #1", "~1кг*6": the unit already
                    # has its number on the left, so the right one is unrelated.
                    left_number = numbers_by_index.get(unit.index - 1)
                    has_left_number = left_number is not None and left_number.value > 0
                    if is_dotted_single_letter or has_left_number:
                        continue
                candidate = self._make_candidate(
                    number=number,
                    unit=unit,
                    expected_kind=expected_kind,
                )
                candidates.append(candidate)

        return self._deduplicate_and_sort(candidates)

    def parse_one(
            self,
            text: str,
            *,
            expected_kind: QuantityKind,
            auto_accept_threshold: Decimal = Decimal("0.85"),
            ambiguity_delta: Decimal = Decimal("0.10"),
    ) -> QuantityParseResult:
        """Resolve exactly one quantity of the requested kind.

        - no candidates: ``not_found``
        - two materially different close candidates: ``ambiguous``
        - best candidate below threshold: ``low_confidence``
        - otherwise: ``parsed``
        """
        candidates = self.extract_all(text, expected_kind=expected_kind)
        if not candidates:
            return QuantityParseResult(
                status=ParseStatus.not_found,
                quantity=None,
                confidence=Decimal("0"),
                warnings=(f"No {expected_kind} quantity found",),
            )

        best = candidates[0]
        competing = [
            candidate
            for candidate in candidates[1:]
            if candidate.quantity.value != best.quantity.value
               and best.confidence - candidate.confidence <= ambiguity_delta
        ]
        if competing:
            return QuantityParseResult(
                status=ParseStatus.ambiguous,
                quantity=None,
                confidence=best.confidence,
                candidates=candidates,
                warnings=("Several close candidates have different values",),
            )

        if best.confidence < auto_accept_threshold:
            return QuantityParseResult(
                status=ParseStatus.low_confidence,
                quantity=None,
                confidence=best.confidence,
                candidates=candidates,
                warnings=("Best candidate is below auto-accept threshold",),
            )

        return QuantityParseResult(
            status=ParseStatus.parsed,
            quantity=best.quantity,
            confidence=best.confidence,
            candidates=candidates,
        )

    def _tokenize(self, text: str) -> list[_Token]:
        return [
            _Token(
                text=match.group(0).lower(),
                index=index,
                start=match.start(),
                end=match.end(),
            )
            for index, match in enumerate(self.TOKEN_PATTERN.finditer(text))
        ]

    def _is_range_part(self, tokens: list[_Token], index: int, text: str) -> bool:
        """Whether the digit token is joined to a neighbour digit by ``-`` or ``/``."""
        for left, right in ((index - 1, index), (index, index + 1)):
            if left < 0 or right >= len(tokens):
                continue
            if not (tokens[left].text[0].isdigit() and tokens[right].text[0].isdigit()):
                continue
            separator = text[tokens[left].end:tokens[right].start].strip()
            if separator in self.RANGE_SEPARATORS:
                return True
        return False

    def _is_label(self, token: _Token, text: str) -> bool:
        """Whether the number is an ordinal label: ``№4``, ``#1``, ``№ 2``."""
        position = token.start - 1
        while position >= 0 and text[position].isspace():
            position -= 1
        return position >= 0 and text[position] in self.LABEL_PREFIXES

    def _extract_numbers(self, tokens: list[_Token], text: str) -> list[_NumberToken]:
        result: list[_NumberToken] = []
        for token in tokens:
            if self._is_label(token, text):
                continue

            if token.text in self._numbers:
                result.append(
                    _NumberToken(
                        value=self._numbers[token.text],
                        index=token.index,
                        source="word",
                    ),
                )
                continue

            if not token.text[0].isdigit():
                continue

            number_text = token.text.translate(self.DIGIT_GROUP_SEPARATORS).replace(",", ".")
            integer_part, _, fraction_part = number_text.partition(".")
            if (
                    len(integer_part) > self.MAX_INTEGER_DIGITS
                    or len(fraction_part) > self.MAX_FRACTION_DIGITS
            ):
                continue

            try:
                value = Decimal(number_text)
            except InvalidOperation:
                continue

            result.append(
                _NumberToken(
                    value=value,
                    index=token.index,
                    source="digit",
                    in_range=self._is_range_part(tokens, token.index, text),
                ),
            )
        return result

    def _extract_units(self, tokens: Iterable[_Token]) -> list[_UnitToken]:
        result: list[_UnitToken] = []
        for token in tokens:
            normalized_unit = token.text.rstrip(".")
            unit_data = self._units.get(normalized_unit)
            if unit_data is None:
                continue

            kind, target_unit, multiplier = unit_data.kind, unit_data.unit, unit_data.multiplier
            result.append(
                _UnitToken(
                    raw_unit=normalized_unit,
                    kind=kind,
                    target_unit=target_unit,
                    multiplier=multiplier,
                    index=token.index,
                    has_trailing_dot=token.text != normalized_unit,
                ),
            )
        return result

    def _make_candidate(
            self,
            *,
            number: _NumberToken,
            unit: _UnitToken,
            expected_kind: QuantityKind | None,
    ) -> QuantityCandidate:
        distance = abs(number.index - unit.index)
        reasons: list[Reason] = []

        if distance == 1:
            confidence = Decimal("0.95")
            reasons.append(Reason.adjacent_number_and_unit)
        else:
            confidence = Decimal("0.75")
            reasons.append(Reason.nearby_number_and_unit)

        if unit.index < number.index:
            confidence -= Decimal("0.10")
            reasons.append(Reason.reversed_order)

        if number.source == "word":
            confidence -= Decimal("0.08")
            reasons.append(Reason.number_written_as_word)

        if number.in_range:
            confidence -= self.RANGE_PENALTY
            reasons.append(Reason.number_in_range_or_fraction)

        if unit.has_trailing_dot:
            confidence -= Decimal("0.03")
            reasons.append(Reason.unit_with_trailing_dot)

        if expected_kind is not None and unit.kind == expected_kind:
            confidence = min(Decimal("1.00"), confidence + Decimal("0.05"))
            reasons.append(Reason.expected_dimension_match)

        quantity = NormalizedQuantity(
            value=self._normalize_decimal(number.value * unit.multiplier),
            unit=unit.target_unit,
            kind=unit.kind,
            source_value=number.value,
            source_unit=unit.raw_unit,
        )
        return QuantityCandidate(
            quantity=quantity,
            confidence=max(Decimal("0"), confidence),
            value_token_index=number.index,
            unit_token_index=unit.index,
            reasons=tuple(reasons),
        )

    @staticmethod
    def _normalize_decimal(value: Decimal) -> Decimal:
        # 1500.0 -> 1500, 12.50 -> 12.5; avoids normalize()'s exponent form (1E+3).
        if value == value.to_integral_value():
            return value.quantize(Decimal("1"))
        return value.normalize()

    @staticmethod
    def _deduplicate_and_sort(
            candidates: list[QuantityCandidate],
    ) -> tuple[QuantityCandidate, ...]:
        unique: dict[tuple[Decimal, Unit, int, int], QuantityCandidate] = {}
        for candidate in candidates:
            key = (
                candidate.quantity.value,
                candidate.quantity.unit,
                candidate.value_token_index,
                candidate.unit_token_index,
            )
            previous = unique.get(key)
            if previous is None or candidate.confidence > previous.confidence:
                unique[key] = candidate

        return tuple(
            sorted(
                unique.values(),
                key=lambda item: (
                    -item.confidence,
                    item.value_token_index,
                    item.unit_token_index,
                ),
            ),
        )
