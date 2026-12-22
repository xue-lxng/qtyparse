"""Built-in languages. A new one needs a module here and a place in ``LANGUAGES``."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from typing import TypeVar

from qtyparse.languages.base import Language, UnitDef
from qtyparse.languages.en import ENGLISH
from qtyparse.languages.kk import KAZAKH
from qtyparse.languages.ru import RUSSIAN

LANGUAGES: dict[str, Language] = {
    language.code: language for language in (RUSSIAN, ENGLISH, KAZAKH)
}

_Meaning = TypeVar("_Meaning", UnitDef, Decimal)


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
            _add(units, word, definition, language)
            if len(word) > 1:
                for suffix in language.unit_suffixes:
                    _add(units, word + suffix, definition, language)
        for word, value in language.numbers.items():
            _add(numbers, word, value, language)
    both = units.keys() & numbers.keys()
    if both:
        raise ValueError(f"Words are both units and numbers: {', '.join(sorted(both))}")
    return units, numbers


def _add(target: dict[str, _Meaning], word: str, meaning: _Meaning, language: Language) -> None:
    word = word.lower()
    if target.setdefault(word, meaning) != meaning:
        raise ValueError(f"Word {word!r} of language {language.code!r} already has another meaning")
