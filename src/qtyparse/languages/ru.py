"""Russian vocabulary."""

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

RUSSIAN = Language(
    code="ru",
    units={
        **aliases(GRAM, "г гр грамм грамма граммы граммов"),
        **aliases(KILOGRAM, "кг килограмм килограмма килограммы килограммов"),
        # "милилитр" is a frequent misspelling.
        **aliases(MILLILITER, "мл миллилитр миллилитра миллилитры миллилитров"),
        **aliases(MILLILITER, "милилитр милилитра милилитры милилитров"),
        **aliases(LITER, "л литр литра литров литры"),
        **aliases(PIECE, "шт штука штуки штук"),
        # Common on Russian packaging. Latin mass units come with English.
        **aliases(MILLILITER, "ml"),
        **aliases(CENTILITER, "cl"),
        **aliases(LITER, "l lt ltr"),
        **aliases(PIECE, "pcs pc"),
    },
    numbers=number_words(
        "ноль один/одна/одно/одну два/две три четыре пять шесть семь восемь девять десять"
    ),
)
