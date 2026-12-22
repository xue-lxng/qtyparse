from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Mapping

from qtyparse.models import QuantityKind, Unit


@dataclass(frozen=True, slots=True)
class UnitDef:
    """What a unit word means: ``value * multiplier`` gives the amount in ``unit``."""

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
    """Vocabulary of one language.

    ``unit_suffixes`` are endings that may follow any unit of two or more letters:
    Kazakh ``литр`` + ``лік`` = ``литрлік``.
    """

    code: str
    units: Mapping[str, UnitDef]
    numbers: Mapping[str, Decimal] = field(default_factory=dict)
    unit_suffixes: tuple[str, ...] = ()


def aliases(definition: UnitDef, words: str) -> dict[str, UnitDef]:
    return dict.fromkeys(words.split(), definition)


def number_words(words: str) -> dict[str, Decimal]:
    """Number words from zero upwards; ``/`` separates forms of the same number."""
    return {
        form: Decimal(value)
        for value, forms in enumerate(words.split())
        for form in forms.split("/")
    }
