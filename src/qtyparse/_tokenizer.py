"""Finds numbers and units in raw text."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from qtyparse.languages.base import UnitDef

# A regular space does not group digits: "сорт 2 700 г" is grade 2 and 700 g.
# Words take any letters: a fixed alphabet would split "5 гүл" into "5 г" and "л".
_TOKEN = re.compile(
    r"(?<!\d)\d{1,3}(?:[\u00a0\u202f]\d{3}(?!\d))+(?:[.,]\d+)?"
    r"|(?<![\d.,])[1-9]\d{0,2}(?:(?:,\d{3})+\.|(?:\.\d{3})+,)\d+"  # 1,500.5
    r"|(?<![\d.,])[1-9]\d{0,2}(?:(?:,\d{3}){2,}|(?:\.\d{3}){2,})(?![.,]?\d)"  # 1,000,000
    r"|(?<![\w.,])\.\d+"  # .5
    r"|\d+(?:[.,]\d+)?"
    r"|[^\W\d_²³¹¼-¾]+\.?",
)
_POSSIBLE_THOUSANDS = re.compile(r"[1-9]\d{0,2}[.,]\d{3}")
_SPACES = str.maketrans("", "", "\u00a0\u202f")
_FRACTIONS = frozenset("¼½¾")
_RANGE_SEPARATORS = frozenset("-–—/")
_LABEL_PREFIXES = frozenset("#№")

# Longer numbers are barcodes or article numbers.
_MAX_INTEGER_DIGITS = 9
_MAX_FRACTION_DIGITS = 6


@dataclass(frozen=True, slots=True)
class NumberToken:
    """A number written in digits or as a word."""

    value: Decimal
    index: int
    is_word: bool = False
    in_range: bool = False
    maybe_thousands: bool = False


@dataclass(frozen=True, slots=True)
class UnitToken:
    """A known unit word."""

    text: str
    definition: UnitDef
    index: int
    has_trailing_dot: bool


@dataclass(frozen=True, slots=True)
class Scan:
    """Numbers by token index, units in text order."""

    numbers: dict[int, NumberToken]
    units: list[UnitToken]
    token_count: int


def scan(text: str, units: Mapping[str, UnitDef], numbers: Mapping[str, Decimal]) -> Scan:
    """Split the text into tokens and pick out numbers and units."""
    matches = list(_TOKEN.finditer(text))
    found_numbers: dict[int, NumberToken] = {}
    found_units: list[UnitToken] = []
    for index, match in enumerate(matches):
        token = match.group().lower()
        word = token.rstrip(".")
        if word in units:
            found_units.append(UnitToken(word, units[word], index, token != word))
        if _is_label(match, text):
            continue
        if token in numbers:
            found_numbers[index] = NumberToken(numbers[token], index, is_word=True)
        elif _is_digits(token):
            value = _parse_number(token)
            if value is not None:
                found_numbers[index] = NumberToken(
                    value,
                    index,
                    in_range=_is_range_part(matches, index, text),
                    maybe_thousands=_POSSIBLE_THOUSANDS.fullmatch(token) is not None,
                )
    return Scan(found_numbers, found_units, len(matches))


def _is_digits(token: str) -> bool:
    return token.lstrip(".")[:1].isdigit()


def _parse_number(token: str) -> Decimal | None:
    digits = token.translate(_SPACES)
    if "," in digits and "." in digits:
        digits = digits.replace("," if digits.rfind(",") < digits.rfind(".") else ".", "")
    elif digits.count(",") > 1 or digits.count(".") > 1:
        digits = digits.replace(",", "").replace(".", "")
    digits = digits.replace(",", ".")
    integer, _, fraction = digits.partition(".")
    if len(integer) > _MAX_INTEGER_DIGITS or len(fraction) > _MAX_FRACTION_DIGITS:
        return None
    try:
        return Decimal(digits)
    except InvalidOperation:  # "①"
        return None


def _is_label(match: re.Match[str], text: str) -> bool:
    """Whether the token is a label such as ``№4`` or ``# 1``."""
    position = match.start() - 1
    while position >= 0 and text[position].isspace():
        position -= 1
    return position >= 0 and text[position] in _LABEL_PREFIXES


def _is_range_part(matches: list[re.Match[str]], index: int, text: str) -> bool:
    """Whether the number is part of ``0,5-1``, ``1/2`` or ``1½``."""
    position = matches[index].end()
    while position < len(text) and text[position].isspace():
        position += 1
    if position < len(text) and text[position] in _FRACTIONS:
        return True
    for left, right in ((index - 1, index), (index, index + 1)):
        if left < 0 or right >= len(matches):
            continue
        if not (_is_digits(matches[left].group()) and _is_digits(matches[right].group())):
            continue
        if text[matches[left].end() : matches[right].start()].strip() in _RANGE_SEPARATORS:
            return True
    return False
