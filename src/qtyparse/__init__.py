"""Extract normalized quantities (mass, volume, count) from product names."""

from importlib.metadata import PackageNotFoundError, version

from qtyparse.languages.base import Language, UnitDef
from qtyparse.models import (
    NormalizedQuantity,
    ParseStatus,
    QuantityCandidate,
    QuantityKind,
    QuantityParseResult,
    Reason,
    Unit,
)
from qtyparse.parser import QuantityParser

try:
    __version__ = version("qtyparse")
except PackageNotFoundError:
    __version__ = "0+unknown"

__all__ = [
    "Language",
    "NormalizedQuantity",
    "ParseStatus",
    "QuantityCandidate",
    "QuantityKind",
    "QuantityParseResult",
    "QuantityParser",
    "Reason",
    "Unit",
    "UnitDef",
    "__version__",
]
