"""Built-in languages. A new one needs a module here and a place in ``LANGUAGES``."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal
from typing import TypeVar

from qtyparse.languages.base import WORD_PATTERN, Language, UnitDef
from qtyparse.languages.en import ENGLISH
from qtyparse.languages.kk import KAZAKH
from qtyparse.languages.ru import RUSSIAN

LANGUAGES: dict[str, Language] = {
    language.code: language for language in (RUSSIAN, ENGLISH, KAZAKH)
}

_Meaning = TypeVar("_Meaning", UnitDef, Decimal)

# Keeps every product within the 28 digits of the decimal context.
_MAX_VALUE = Decimal(1_000_000_000)

_UNIT_WORD = re.compile(WORD_PATTERN)
_NUMBER_WORD = re.compile(WORD_PATTERN + r"\.?")


def resolve_languages(languages: Iterable[str | Language] | None) -> tuple[Language, ...]:
    """Turn language codes into languages; ``None`` means all built-in ones."""
    if languages is None:
        return tuple(LANGUAGES.values())
    if isinstance(languages, (str, Language)):
        languages = (languages,)

    result = []
    for language in languages:
        if isinstance(language, str):
            if language not in LANGUAGES:
                raise ValueError(
                    f"Unknown language {language!r}, available: {', '.join(LANGUAGES)}"
                )
            language = LANGUAGES[language]
        result.append(language)
    if not result:
        raise ValueError("At least one language is required")
    return tuple(result)


def merge_vocabularies(
    languages: Iterable[Language],
) -> tuple[dict[str, UnitDef], dict[str, Decimal]]:
    """Join the words of all languages; a word may repeat only with the same meaning."""
    units: dict[str, UnitDef] = {}
    numbers: dict[str, Decimal] = {}
    for language in languages:
        for word, definition in language.units.items():
            if not _is_usable(definition.multiplier) or definition.multiplier == 0:
                raise ValueError(
                    f"Multiplier of {word!r} in language {language.code!r} "
                    f"must be a positive finite Decimal up to {_MAX_VALUE}"
                )
            suffixes = language.unit_suffixes if len(word) > 1 else ()
            for form in (word, *(word + suffix for suffix in suffixes)):
                _check_word(form, _UNIT_WORD, language)
                _add(units, form, definition, language)
        for word, value in language.numbers.items():
            _check_word(word, _NUMBER_WORD, language)
            if not _is_usable(value):
                raise ValueError(
                    f"Value of {word!r} in language {language.code!r} "
                    f"must be a non-negative finite Decimal up to {_MAX_VALUE}"
                )
            _add(numbers, word, value, language)
    both = units.keys() & numbers.keys()
    if both:
        raise ValueError(f"Words are both units and numbers: {', '.join(sorted(both))}")
    return units, numbers


def _is_usable(value: object) -> bool:
    # A float would fail only later, when a text matches.
    return isinstance(value, Decimal) and value.is_finite() and 0 <= value <= _MAX_VALUE


def _check_word(word: str, pattern: re.Pattern[str], language: Language) -> None:
    """Reject words that the tokenizer never produces: they would silently match nothing."""
    if not pattern.fullmatch(word):
        raise ValueError(
            f"Word {word!r} of language {language.code!r} must be a single word of letters"
        )


def _add(target: dict[str, _Meaning], word: str, meaning: _Meaning, language: Language) -> None:
    word = word.lower()
    if target.setdefault(word, meaning) != meaning:
        raise ValueError(f"Word {word!r} of language {language.code!r} already has another meaning")
