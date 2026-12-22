"""Kazakh vocabulary."""

from qtyparse.languages.base import (
    GRAM,
    KILOGRAM,
    LITER,
    MILLILITER,
    PIECE,
    Language,
    aliases,
    number_words,
)

KAZAKH = Language(
    code="kk",
    units={
        **aliases(GRAM, "г гр грамм грам"),
        **aliases(KILOGRAM, "кг келі килограмм килограм"),
        **aliases(MILLILITER, "мл миллилитр"),
        **aliases(LITER, "л литр"),
        **aliases(PIECE, "дана"),
    },
    numbers=number_words("нөл бір екі үш төрт бес алты жеті сегіз тоғыз он"),
    # "1 литрлік", "500 грамдық", "10 даналық"
    unit_suffixes=("лік", "дік", "тік", "лық", "дық", "тық"),
)
