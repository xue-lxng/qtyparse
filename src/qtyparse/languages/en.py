"""English vocabulary."""

from qtyparse.languages.base import (
    CENTILITER,
    GRAM,
    KILOGRAM,
    LITER,
    MILLILITER,
    PIECE,
    Language,
    aliases,
    number_words,
)

ENGLISH = Language(
    code="en",
    units={
        **aliases(GRAM, "g gr gm gms gram grams"),
        **aliases(KILOGRAM, "kg kgs kilogram kilograms"),
        **aliases(MILLILITER, "ml milliliter milliliters millilitre millilitres"),
        **aliases(CENTILITER, "cl centiliter centiliters centilitre centilitres"),
        **aliases(LITER, "l lt ltr liter liters litre litres"),
        **aliases(PIECE, "pc pcs piece pieces"),
    },
    numbers=number_words("zero one two three four five six seven eight nine ten"),
)
