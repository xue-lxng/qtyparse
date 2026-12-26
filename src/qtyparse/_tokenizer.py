"""Finds numbers and units in raw text."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation

from qtyparse.languages.base import WORD_PATTERN, UnitDef

# A regular space does not group digits: "сорт 2 700 г" is grade 2 and 700 g.
_TOKEN = re.compile(
    r"(?<!\d)\d{1,3}(?:[\u00a0\u2009\u202f]\d{3}(?!\d))+(?:[.,]\d+)?"
    r"|(?<![\d.,])[1-9]\d{0,2}(?:(?:,\d{3})+\.|(?:\.\d{3})+,)\d+"  # 1,500.5
    r"|(?<![\d.,])[1-9]\d{0,2}(?:(?:,\d{3}){2,}|(?:\.\d{3}){2,})(?![.,]?\d)"  # 1,000,000
    r"|(?<![\w.,])\.\d+"  # .5
    r"|\d+(?:[.,]\d+)?"
    rf"|{WORD_PATTERN}\.?",
)
_POSSIBLE_THOUSANDS = re.compile(r"[1-9]\d{0,2}[.,]\d{3}")
_SPACES = str.maketrans("", "", "\u00a0\u2009\u202f")
_FRACTIONS = frozenset("¼½¾")
_DASHES = frozenset("-\u2010\u2011\u2012\u2013\u2014\u2015\u2212")  # hyphens, dashes, minus
_RANGE_SEPARATORS = _DASHES | {"/", "\u2044", "~", "..", "...", "…"}  # \u2044 is a fraction slash
_PERCENT_SIGNS = frozenset("%‰％﹪")
_UNIT_BREAKS = frozenset(",.;:/")
_LABEL_PREFIXES = frozenset("#№")

# Longer numbers are barcodes or article numbers.
_MAX_INTEGER_DIGITS = 9
_MAX_FRACTION_DIGITS = 6


@dataclass(frozen=True, slots=True)
class NumberToken:
    """A number written in digits or as a word.

    Attributes:
        value: The number.
        index: Position among all tokens.
        is_word: Written as a word.
        in_range: Part of a range or a fraction.
        maybe_thousands: The separator may group thousands.
        describes_next_word: ``1 сорт``, unless a colon ties the number to the text before it.
        before_punctuation: Punctuation separates it from the next token.
        maybe_price: May continue a price: 500 in ``$1 500``.
        maybe_split_decimal: Part of ``1, 5``, which may be 1.5, or of ``1,5,5``.
    """

    value: Decimal
    index: int
    is_word: bool = False
    in_range: bool = False
    maybe_thousands: bool = False
    describes_next_word: bool = False
    before_punctuation: bool = False
    maybe_price: bool = False
    maybe_split_decimal: bool = False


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
    price_index: int | None = None  # last token that is, or may continue, a price
    for index, match in enumerate(matches):
        token = match.group().lower()
        word = token.rstrip(".")
        if word in units:
            found_units.append(UnitToken(word, units[word], index, token != word))
        if _is_label(match, text):
            continue
        if token in numbers:
            found_numbers[index] = NumberToken(
                numbers[token],
                index,
                is_word=True,
                describes_next_word=_describes_next_word(matches, index, text),
                before_punctuation=_is_before_punctuation(matches, index, text),
            )
        elif _is_digits(token):
            if _is_percentage_or_price(match, text):
                price_index = index
                continue
            maybe_price = (
                price_index is not None
                and price_index == index - 1
                and _continues_digits(matches, index, text)
            )
            if maybe_price:
                price_index = index
            value = _parse_number(token)
            if value is not None:
                is_split = index - 1 in found_numbers and _is_split_decimal(matches, index, text)
                if is_split:
                    left = found_numbers[index - 1]
                    found_numbers[index - 1] = replace(left, maybe_split_decimal=True)
                found_numbers[index] = NumberToken(
                    value,
                    index,
                    in_range=_is_range_part(matches, index, text),
                    maybe_thousands=_POSSIBLE_THOUSANDS.fullmatch(token) is not None,
                    describes_next_word=_describes_next_word(matches, index, text),
                    before_punctuation=_is_before_punctuation(matches, index, text),
                    maybe_price=maybe_price,
                    maybe_split_decimal=is_split,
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
    position = _skip_spaces_back(text, match.start())
    return position >= 0 and text[position] in _LABEL_PREFIXES


def _is_percentage_or_price(match: re.Match[str], text: str) -> bool:
    """Whether the number is ``45%``, ``500₸`` or ``$5``."""
    following = _skip_spaces(text, match.end())
    if following < len(text) and (
        text[following] in _PERCENT_SIGNS or _is_currency(text[following])
    ):
        return True
    symbol = _skip_spaces_back(text, match.start())
    if symbol < 0 or not _is_currency(text[symbol]):
        return False
    # In "500₸ 5 кг" the sign belongs to 500, in "5 $10" to 10.
    previous = _skip_spaces_back(text, symbol)
    if previous < 0 or not text[previous].isdigit():
        return True
    return symbol == match.start() - 1 and previous < symbol - 1


def _is_currency(char: str) -> bool:
    return unicodedata.category(char) == "Sc"


def _continues_digits(matches: list[re.Match[str]], index: int, text: str) -> bool:
    """Whether a space may group the digits of this token and the previous one: ``1 500``."""
    left, right = matches[index - 1].group(), matches[index].group()
    return (
        len(left) <= 3
        and left.isdigit()
        and len(right) == 3
        and right.isdigit()
        and _gap(matches, index - 1, text) == " "
    )


def _is_split_decimal(matches: list[re.Match[str]], index: int, text: str) -> bool:
    """Whether the token and the previous one may be ``1,5`` typed with a space.

    Lists such as ``Pack of 6, 500 g`` look the same, so only one digit after the comma
    counts, or any digits after ``0,``. Without a space both are pieces of one malformed
    number: ``1,000,000,5``.
    """
    left, right = matches[index - 1].group(), matches[index].group()
    gap = _gap(matches, index - 1, text)
    if gap in (",", ".") and _is_digits(left):
        return True
    if not (left.isdigit() and right.isdigit() and (left == "0" or len(right) == 1)):
        return False
    start = matches[index - 1].start()
    if start > 0 and text[start - 1].isalpha():  # "С1, 5 шт"
        return False
    return gap.strip() == ","


def _skip_spaces(text: str, position: int) -> int:
    """Index of the first non-space character from ``position`` on, or the text length."""
    while position < len(text) and text[position].isspace():
        position += 1
    return position


def _skip_spaces_back(text: str, end: int) -> int:
    """Index of the last non-space character before ``end``, or -1."""
    position = end - 1
    while position >= 0 and text[position].isspace():
        position -= 1
    return position


def _describes_next_word(matches: list[re.Match[str]], index: int, text: str) -> bool:
    """Whether a word follows directly: ``1 сорт``, ``1-й``, but not ``г: 400 Беларусь``."""
    if index + 1 == len(matches) or _is_digits(matches[index + 1].group()):
        return False
    if index > 0 and ":" in _gap(matches, index - 1, text):
        return False
    gap = _gap(matches, index, text)
    return gap in _DASHES or not gap.strip()


def _is_before_punctuation(matches: list[re.Match[str]], index: int, text: str) -> bool:
    """Whether ``5, г``, ``5: г`` or ``5 - г`` follows, but not ``5-г``."""
    if index + 1 == len(matches):
        return False
    gap = _gap(matches, index, text)
    if not _UNIT_BREAKS.isdisjoint(gap):
        return True
    return gap.strip() in _DASHES and gap[0].isspace() and gap[-1].isspace()


def _gap(matches: list[re.Match[str]], index: int, text: str) -> str:
    """Text between the token and the next one."""
    return text[matches[index].end() : matches[index + 1].start()]


def _is_range_part(matches: list[re.Match[str]], index: int, text: str) -> bool:
    """Whether the number is part of ``0,5-1``, ``1/2`` or ``1½``."""
    position = _skip_spaces(text, matches[index].end())
    if position < len(text) and text[position] in _FRACTIONS:
        return True
    for left, right in ((index - 1, index), (index, index + 1)):
        if left < 0 or right >= len(matches):
            continue
        if not (_is_digits(matches[left].group()) and _is_digits(matches[right].group())):
            continue
        if _gap(matches, left, text).strip() in _RANGE_SEPARATORS:
            return True
    return False
