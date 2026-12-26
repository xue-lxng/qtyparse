"""Building blocks for language vocabularies."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from qtyparse.models import QuantityKind, Unit

# What the tokenizer sees as one word. Vocabulary words must match it to be found.
# Any letters are allowed: a fixed alphabet would split "5 гүл" into "5 г" and "л".
WORD_PATTERN = r"[^\W\d_²³¹¼-¾]+"


@dataclass(frozen=True, slots=True)
class UnitDef:
    """Meaning of a unit word.

    Attributes:
        kind: What the unit measures.
        unit: Unit the value is converted to.
        multiplier: How many grams, milliliters or pieces one such unit holds, above zero,
            up to 1000000000.
    """

    kind: QuantityKind
    unit: Unit
    multiplier: Decimal


GRAM = UnitDef(QuantityKind.mass, Unit.gram, Decimal("1"))
KILOGRAM = UnitDef(QuantityKind.mass, Unit.gram, Decimal("1000"))
MILLILITER = UnitDef(QuantityKind.volume, Unit.milliliter, Decimal("1"))
CENTILITER = UnitDef(QuantityKind.volume, Unit.milliliter, Decimal("10"))
LITER = UnitDef(QuantityKind.volume, Unit.milliliter, Decimal("1000"))
PIECE = UnitDef(QuantityKind.count, Unit.piece, Decimal("1"))


@dataclass(frozen=True, slots=True, eq=False)
class Language:
    """Vocabulary of one language. Case does not matter.

    Units and numbers are single words of letters, without spaces or digits.
    Write units without a trailing dot, the parser accepts both forms in text.

    Attributes:
        code: Short name such as ``en``.
        units: Unit words and their meanings.
        numbers: Number words and their values, from zero up to 1000000000.
        unit_suffixes: Endings allowed after units of two or more letters:
            Kazakh ``литр`` + ``лік`` = ``литрлік``.
    """

    code: str
    units: Mapping[str, UnitDef]
    numbers: Mapping[str, Decimal] = field(default_factory=dict)
    unit_suffixes: tuple[str, ...] = ()


def aliases(definition: UnitDef, words: str) -> dict[str, UnitDef]:
    """Give every word in a space-separated string the same meaning."""
    return dict.fromkeys(words.split(), definition)


def number_words(words: str) -> dict[str, Decimal]:
    """Number words from zero upwards; ``/`` separates forms of the same number."""
    return {
        form: Decimal(value)
        for value, forms in enumerate(words.split())
        for form in forms.split("/")
    }
