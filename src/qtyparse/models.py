"""Public result types."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class QuantityKind(StrEnum):
    mass = "mass"
    volume = "volume"
    count = "count"


class Unit(StrEnum):
    gram = "g"
    milliliter = "ml"
    piece = "pcs"


class ParseStatus(StrEnum):
    parsed = "parsed"
    not_found = "not_found"
    ambiguous = "ambiguous"
    low_confidence = "low_confidence"


@dataclass(frozen=True, slots=True)
class NormalizedQuantity:
    value: Decimal
    unit: Unit
    kind: QuantityKind
    source_value: Decimal
    source_unit: str


@dataclass(frozen=True, slots=True)
class QuantityCandidate:
    quantity: NormalizedQuantity
    confidence: Decimal
    value_token_index: int
    unit_token_index: int
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class QuantityParseResult:
    status: ParseStatus
    quantity: NormalizedQuantity | None
    confidence: Decimal
    candidates: tuple[QuantityCandidate, ...] = ()
    warnings: tuple[str, ...] = ()
