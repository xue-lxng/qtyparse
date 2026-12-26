import time
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any

import pytest

from qtyparse import ParseStatus, QuantityKind, QuantityParser, Reason
from tests.helpers import COUNT, MASS, VOLUME, assert_parsed, assert_status


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Молоко 1 л 950 г", VOLUME, "1000"),
        ("Молоко 1 л 950 г", MASS, "950"),
        ("Банка 1 л 2 шт", VOLUME, "1000"),
        ("Банка 1 л 2 шт", COUNT, "2"),
        ("Бутылка 0.5 л, вес 650 г", VOLUME, "500"),
        ("Бутылка 0.5 л, вес 650 г", MASS, "650"),
        ("500 г 2 шт", MASS, "500"),
        ("500 г 2 шт", COUNT, "2"),
        ("Дл. 30 см, объём 500 мл", VOLUME, "500"),
    ],
)
def test_several_kinds_in_one_name(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


def test_extract_all_returns_every_kind(parser: QuantityParser) -> None:
    found = {
        (candidate.quantity.kind, candidate.quantity.value)
        for candidate in parser.extract_all("Молоко 1 л 950 г 2 шт")
    }
    assert found == {(VOLUME, Decimal(1000)), (MASS, Decimal(950)), (COUNT, Decimal(2))}


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Вес, г: 400", MASS, "400"),
        ("Вес, г 400", MASS, "400"),
        ("Объём, л: 1,5", VOLUME, "1500"),
        ("Объём, мл: 500", VOLUME, "500"),
        ("2 штуки грамм 400", MASS, "400"),
        ("0 грамм 400", MASS, "400"),
        ("2 штуки грамм 400", COUNT, "2"),
    ],
)
def test_unit_before_number(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Коврик дл. 60 см", VOLUME),
        ("Шланг дл 15 м", VOLUME),
        ("сл. 2 ст", VOLUME),
        ("Стекло л. 3", VOLUME),
        ("г. Москва, 5 шт", MASS),
    ],
)
def test_abbreviations_are_not_units(parser: QuantityParser, text: str, kind: QuantityKind) -> None:
    assert_status(parser, text, kind, ParseStatus.not_found)


@pytest.mark.parametrize("text", ["5 гүл", "3 гүлқайыр", "2 gâteaux", "5 lö"])
def test_words_are_not_split_at_unknown_letters(parser: QuantityParser, text: str) -> None:
    assert parser.extract_all(text) == ()


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Бедро куриное замороженное 300г 1 категория", MASS, "300"),
        ("БЕДРО КУРИНОЕ ОТБОРНОЕ 2.5 КГ 2 КАТЕГОРИЯ АЛЕЛЬ", MASS, "2500"),
        ("Задняя нога баранины бескостная с/м ПАКЕТ ~1кг*6", MASS, "1000"),
        ("Мука панировочная Кляр Мидори 1кг/10шт/24мес", COUNT, "10"),
        ("Удилище Caiman карповое Carpodrome II 3,9м 3,75lbs 2pcs 211819", COUNT, "2"),
    ],
)
def test_number_after_a_complete_pair_is_ignored(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Кувшин 1\u00a0500 мл", VOLUME, "1500"),
        ("Мука 1\u202f200 г", MASS, "1200"),
        ("10\u00a0000 шт", COUNT, "10000"),
        ("Мука 1\u2009500 г", MASS, "1500"),
        ("1\u00a0250,5 г", MASS, "1250.5"),
        ("Артикул 12345 500 мл", VOLUME, "500"),
        ("Артикул 12\u00a03456 г", MASS, "3456"),
        ("шт 2 50 грамм", MASS, "50"),
    ],
)
def test_digit_groups(parser: QuantityParser, text: str, kind: QuantityKind, expected: str) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Говядина с костями сорт 2 700г Беларусь", "700"),
        ("МАКАРОНЫ СУЛТАН РОЖКИ 5 400ГР П/П", "400"),
        ("Хлеб Столичный Пекарня №1 400 г ГОСТ #5", "400"),
        ("Капуста белокочанная сорт 1 500г с огорода сочная", "500"),
    ],
)
def test_regular_space_does_not_group_digits(
    parser: QuantityParser, text: str, expected: str
) -> None:
    assert_parsed(parser, text, MASS, expected)


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Organic Творог премиум 6% 220 г #5", MASS, "220"),
        ("Кефир диетический 2% 500 мл #4", VOLUME, "500"),
        ("МАКАРОНЫ РОЖКИ №4 400ГР", MASS, "400"),
    ],
)
def test_labels_do_not_hide_quantities(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Говядина с костями для бульона кг #3", MASS),
        ("Фиш Лещ пласт вес. #566 (кг)", MASS),
        ("Хлеб из муки 1 сорта бездрожжевой (шт) #3", COUNT),
        ("Рожки № 5 кг", MASS),
    ],
)
def test_labels_are_not_quantities(parser: QuantityParser, text: str, kind: QuantityKind) -> None:
    assert_status(parser, text, kind, ParseStatus.not_found)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("1/2 л", VOLUME),
        ("0,5-1 л", VOLUME),
        ("Объём 1,5/2 л", VOLUME),
        ("0,5 – 1 л", VOLUME),
        ("0,5—1 л", VOLUME),
        ("250-300 г", MASS),
        (".5-1 л", VOLUME),
        ("1½ л", VOLUME),
        ("1 ½ л", VOLUME),
        ("1¼ л", VOLUME),
        ("2¾ л", VOLUME),
        ("5\u201010 кг", MASS),
        ("5\u201110 кг", MASS),
        ("5\u201210 кг", MASS),
        ("5\u201510 кг", MASS),
        ("5\u221210 кг", MASS),
        ("5~10 кг", MASS),
        ("5..10 кг", MASS),
        ("5...10 кг", MASS),
        ("5…10 кг", MASS),
        ("1\u20442 л", VOLUME),
    ],
)
def test_ranges_and_fractions_are_not_accepted(
    parser: QuantityParser, text: str, kind: QuantityKind
) -> None:
    assert_status(parser, text, kind, ParseStatus.low_confidence)
    best = parser.extract_all(text, expected_kind=kind)[0]
    assert Reason.number_in_range_or_fraction in best.reasons


@pytest.mark.parametrize("text", ["- 500 мл", "Объём - 500 мл"])
def test_leading_dash_is_not_a_range(parser: QuantityParser, text: str) -> None:
    assert_parsed(parser, text, VOLUME, "500")


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Сыр 45% кг", MASS),
        ("Сыр 45 % кг", MASS),
        ("Творог 9% (кг)", MASS),
        ("Молоко 3,2% л", VOLUME),
        ("Молоко 2,5%, шт", COUNT),
        ("Раствор 5‰ л", VOLUME),
        ("Сыр кг 45%", MASS),
        ("Сыр вес. кг, 45%", MASS),
        ("Сыр 45％ кг", MASS),
        ("Сыр 45﹪ кг", MASS),
    ],
)
def test_percentages_are_not_quantities(
    parser: QuantityParser, text: str, kind: QuantityKind
) -> None:
    assert_status(parser, text, kind, ParseStatus.not_found)


@pytest.mark.parametrize(
    "text",
    [
        "Яблоки 500₸/кг",
        "Яблоки 500 ₽ / кг",
        "Apples 3€/kg",
        "$5/kg",
        "$ 5/kg",
        "Яблоки кг 500₸",
        "Яблоки 500₾ кг",
        "Яблоки 500 ₼ кг",
        "Яблоки 500₺ кг",
        "Apples 50¢ kg",
        "Apples ＄5 kg",
        "Рис №5 $10 кг",
        "Rice 5 $10/kg",
    ],
)
def test_prices_are_not_quantities(parser: QuantityParser, text: str) -> None:
    assert_status(parser, text, MASS, ParseStatus.not_found)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Сыр 45% 200 г", "200"),
        ("Сыр 200 г 45%", "200"),
        ("Яблоки 500₸ 5 кг", "5000"),
        ("Яблоки 5 кг 500₸/кг", "5000"),
        ("Apples $10 5 kg", "5000"),
        ("Яблоки 500 ₸ 5 кг", "5000"),
        ("Яблоки 500₸5 кг", "5000"),
    ],
)
def test_percentages_and_prices_do_not_hide_quantities(
    parser: QuantityParser, text: str, expected: str
) -> None:
    assert_parsed(parser, text, MASS, expected)


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Говядина кг 1 категория", MASS),
        ("Мясо (кг) 1 сорт", MASS),
        ("Помидоры, кг 3 сорт", MASS),
        ("Мясо кг 1-й сорт", MASS),
        ("Мясо кг 1кат.", MASS),
        ("Мясо кг 1\u2010й сорт", MASS),
        ("Мясо кг 1\u2011й сорт", MASS),
        ("Мясо кг 1\u2013й сорт", MASS),
        ("Хлеб (шт) 1 сорт", COUNT),
    ],
)
def test_grade_after_a_unit_is_not_accepted(
    parser: QuantityParser, text: str, kind: QuantityKind
) -> None:
    assert_status(parser, text, kind, ParseStatus.low_confidence)
    best = parser.extract_all(text, expected_kind=kind)[0]
    assert Reason.number_followed_by_word in best.reasons


@pytest.mark.parametrize("text", ["Вес, г: 400 Беларусь", "Вес (г) : 400 Беларусь"])
def test_colon_binds_the_number_to_the_unit(parser: QuantityParser, text: str) -> None:
    assert_parsed(parser, text, MASS, "400")


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("ул. Абая 5, г. Москва", MASS),
        ("Дом 5. Г. Алматы", MASS),
        ("д. 5; л. 3", VOLUME),
        ("арт. 700, шт", COUNT),
        ("Яблоки 100/кг", MASS),
        ("дом 5: г. Москва", MASS),
        ("дом 5 - г. Москва", MASS),
        ("дом 5 \u2013 г. Москва", MASS),
        ("дом 5 \u2014 г. Москва", MASS),
    ],
)
def test_punctuation_before_a_unit_is_not_accepted(
    parser: QuantityParser, text: str, kind: QuantityKind
) -> None:
    assert_status(parser, text, kind, ParseStatus.low_confidence)
    best = parser.extract_all(text, expected_kind=kind)[0]
    assert Reason.separated_by_punctuation in best.reasons


@pytest.mark.parametrize("text", ["Рис 500-г", "Рис 500 (г)", "Рис 500 -г", "Рис 500- г"])
def test_hyphen_or_bracket_before_a_unit_is_accepted(parser: QuantityParser, text: str) -> None:
    assert_parsed(parser, text, MASS, "500")


@pytest.mark.parametrize(
    "text", ["Rice $1 500 kg", "Rice $ 1 500 kg", "Рис ₸12 500 кг", "Rice $1 250 500 kg"]
)
def test_spaced_price_is_not_accepted(parser: QuantityParser, text: str) -> None:
    assert_status(parser, text, MASS, ParseStatus.low_confidence)
    best = parser.extract_all(text, expected_kind=MASS)[0]
    assert Reason.possible_price in best.reasons


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Rice $10 500 g", "500"),
        ("Rice $10 25 kg", "25000"),
        ("Rice $1000 500 kg", "500000"),
        ("Rice $10, 500 kg", "500000"),
        ("Rice 10$ 500 kg", "500000"),
        ("Rice 1 500 kg", "500000"),
        ("Rice $1 500 5 kg", "5000"),
        ("$5 рис 1 500 кг", "500000"),
        ("$1,5 500 кг", "500000"),
    ],
)
def test_weight_after_a_price_is_accepted(parser: QuantityParser, text: str, expected: str) -> None:
    assert_parsed(parser, text, MASS, expected)


@pytest.mark.parametrize(
    "text",
    [
        "Сок 0, 5 л",
        "Сок 0, 25 л",
        "Сок 1, 5 л",
        "Сок 1 , 5 л",
        "Сок 1,\u00a05 л",
        "Объём, литр: 1, 5",
    ],
)
def test_split_decimal_is_not_accepted(parser: QuantityParser, text: str) -> None:
    assert_status(parser, text, VOLUME, ParseStatus.low_confidence)
    best = parser.extract_all(text, expected_kind=VOLUME)[0]
    assert Reason.possible_split_decimal in best.reasons


@pytest.mark.parametrize(
    "text", ["1,000,000,5 г", "1.000.000.5 г", "1.000.0005 г", "1,5,5 г", "1.2.3 г", "1,2,3 кг"]
)
def test_piece_of_a_malformed_number_is_not_accepted(parser: QuantityParser, text: str) -> None:
    assert_status(parser, text, MASS, ParseStatus.low_confidence)
    best = parser.extract_all(text, expected_kind=MASS)[0]
    assert Reason.possible_split_decimal in best.reasons


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Pack of 6, 500 g", MASS, "500"),
        ("Мука №1, 2 кг", MASS, "2000"),
        ("Яйца С1, 5 шт", COUNT, "5"),
        ("Яйца С0, 10 шт", COUNT, "10"),
        ("Сыр 45%, 5 кг", MASS, "5000"),
        ("Сок 0,5 л, 6 шт", COUNT, "6"),
        ("Молоко 3,2, 1 л", VOLUME, "1000"),
        ("Мука 1, 2,5 кг", MASS, "2500"),
        ("Сок 0, 1,5 л", VOLUME, "1500"),
    ],
)
def test_comma_in_a_list_is_not_a_split_decimal(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


def test_different_values_are_ambiguous(parser: QuantityParser) -> None:
    assert_status(parser, "250 г + 100 г в подарок", MASS, ParseStatus.ambiguous)


@pytest.mark.parametrize("text", ["250 г, 250 г", "0,250 кг (250 г)"])
def test_repeated_value_is_not_ambiguous(parser: QuantityParser, text: str) -> None:
    assert_parsed(parser, text, MASS, "250")


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("9" * 30 + " кг", MASS),
        ("1" * 40 + " мл", VOLUME),
        ("0," + "1" * 40 + " л", VOLUME),
        ("4601234567890 г", MASS),
        ("0,1234567 л", VOLUME),
        ("1\u00a0000\u00a0000\u00a0000 г", MASS),
    ],
)
def test_huge_numbers_are_ignored(parser: QuantityParser, text: str, kind: QuantityKind) -> None:
    assert_status(parser, text, kind, ParseStatus.not_found)


def test_largest_number(parser: QuantityParser) -> None:
    assert_parsed(parser, "999999999,999999 кг", MASS, "999999999999.999")


@pytest.mark.parametrize("text", ["Объём 0 мл", "Вес не указан", "Объём 500", "① л", "½ л"])
def test_not_found(parser: QuantityParser, text: str) -> None:
    assert_status(parser, text, VOLUME, ParseStatus.not_found)


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_blank_text(parser: QuantityParser, text: str) -> None:
    assert parser.extract_all(text) == ()
    assert_status(parser, text, MASS, ParseStatus.not_found)


def test_max_token_distance(parser: QuantityParser) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        parser.extract_all("5 мл", max_token_distance=0)
    assert parser.extract_all("5 больших мл", max_token_distance=1) == ()
    assert len(parser.extract_all("5 мл", max_token_distance=10**9)) == 1


def test_many_quantities(parser: QuantityParser) -> None:
    assert len(parser.extract_all(" ".join(["5 мл"] * 100))) == 100


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("Rice 1,500.5 g", MASS, "1500.5"),
        ("Reis 1.500,5 g", MASS, "1500.5"),
        ("1,000,000 pcs", COUNT, "1000000"),
        ("1.000.000 шт", COUNT, "1000000"),
        ("Сыр 0,350 кг", MASS, "350"),
        ("Сыр 1,250 кг", MASS, "1250"),
        ("Вода 1.500 л", VOLUME, "1500"),
        ("Шафран 0,125 г", MASS, "0.125"),
        ("12,50 г", MASS, "12.5"),
    ],
)
def test_thousands_and_decimal_separators(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("text", "kind"), [("Rice 1,000 g", MASS), ("Рис 1.500 г", MASS), ("2,000 pcs", COUNT)]
)
def test_possible_thousands_are_not_accepted(
    parser: QuantityParser, text: str, kind: QuantityKind
) -> None:
    assert_status(parser, text, kind, ParseStatus.low_confidence)


@pytest.mark.parametrize(
    ("text", "expected"),
    [(".5 l", "500"), ("Cola .33l", "330"), ("(.5 л)", "500"), ("арт.5 л", "5000")],
)
def test_decimal_without_leading_zero(parser: QuantityParser, text: str, expected: str) -> None:
    assert_parsed(parser, text, VOLUME, expected)


@pytest.mark.parametrize("text", ["Вино 2020 г.", "Монета 1997 г", "1999г", "1901 г", "2099 г"])
def test_years_are_not_accepted(parser: QuantityParser, text: str) -> None:
    assert_status(parser, text, MASS, ParseStatus.low_confidence)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Корм 2000 г", "2000"),
        ("Корм 1950 г", "1950"),
        ("Корм 2020 гр", "2020"),
        ("Корм 1899 г", "1899"),
        ("Корм 2101 г", "2101"),
        ("Чай 2020 г. 100 г", "100"),
    ],
)
def test_weights_are_not_years(parser: QuantityParser, text: str, expected: str) -> None:
    assert_parsed(parser, text, MASS, expected)


def test_kind_can_be_a_string(parser: QuantityParser) -> None:
    assert_parsed(parser, "5 г", "mass", "5")  # type: ignore[arg-type]


@pytest.mark.parametrize("kind", ["weight", None])
def test_parse_one_rejects_unknown_kind(parser: QuantityParser, kind: Any) -> None:
    with pytest.raises(ValueError, match="not a valid QuantityKind"):
        parser.parse_one("5 г", expected_kind=kind)


def test_extract_all_rejects_unknown_kind(parser: QuantityParser) -> None:
    with pytest.raises(ValueError, match="not a valid QuantityKind"):
        parser.extract_all("5 г", expected_kind="weight")  # type: ignore[arg-type]


# These results are known limitations from the README, not goals. Update both together.
@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("6x200 ml", VOLUME, "200"),
        ("1 500 г", MASS, "500"),
        ("1'500 g", MASS, "500"),
        ("1812 г.", MASS, "1812"),
        ("1, 25 l", VOLUME, "25000"),
        ("д. 5 (г. Москва)", MASS, "5"),
        ("5 to 10 kg", MASS, "10000"),
        ("Phone 5G", MASS, "5"),
        ("T-shirt L 48", VOLUME, "48000"),
    ],
)
def test_documented_misreads(
    parser: QuantityParser, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("1 kg 500 g", ParseStatus.ambiguous),
        ("g 400 Belarus", ParseStatus.low_confidence),
        ("5 mg", ParseStatus.not_found),
        ("5 oz", ParseStatus.not_found),
        ("5 lb", ParseStatus.not_found),
    ],
)
def test_documented_rejections(parser: QuantityParser, text: str, status: ParseStatus) -> None:
    assert_status(parser, text, MASS, status)


@pytest.mark.parametrize("text", ["Мука 1500 г", "250 г, гр. 400", "два кг", "12,345678 кг"])
def test_caller_decimal_context_is_ignored(parser: QuantityParser, text: str) -> None:
    expected = parser.parse_one(text, expected_kind=MASS)
    with localcontext(prec=1):
        assert parser.parse_one(text, expected_kind=MASS) == expected


@pytest.mark.parametrize("text", ["① л", "Объём 0 мл", "Вода 1,5 л"])
def test_caller_decimal_traps_are_ignored(parser: QuantityParser, text: str) -> None:
    expected = parser.parse_one(text, expected_kind=VOLUME)
    with localcontext() as context:
        context.traps[InvalidOperation] = False
        assert parser.parse_one(text, expected_kind=VOLUME) == expected


@pytest.mark.slow
@pytest.mark.parametrize(
    ("prefix", "repeated", "suffix"),
    [
        ("", "5 мл ", ""),
        ("1", ",000", "0"),
        ("1", "\u00a0000", "0"),
        ("", "1.000,", ""),
        ("", "1-", ""),
        ("", "5% ", ""),
        ("", "$5 ", ""),
        ("$1", " 500", " kg"),
        ("", "1, ", ""),
        ("5", " ", "г"),
        ("#", " ", "5 г"),
    ],
)
def test_long_text_is_linear(
    parser: QuantityParser, prefix: str, repeated: str, suffix: str
) -> None:
    def best_time(repeats: int) -> float:
        text = prefix + repeated * repeats + suffix
        timings = []
        for _ in range(3):
            started = time.perf_counter()
            parser.extract_all(text)
            timings.append(time.perf_counter() - started)
        return min(timings)

    # About 4 when linear, 16 when quadratic.
    assert best_time(20000) / best_time(5000) < 8
