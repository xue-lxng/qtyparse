import time
import unittest
from decimal import Decimal

from qtyparse import ParseStatus, QuantityKind, QuantityParser


class QuantityParserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = QuantityParser()

    def assert_parsed(self, text: str, kind: QuantityKind, expected: str) -> None:
        result = self.parser.parse_one(text, expected_kind=kind)
        self.assertEqual(result.status, ParseStatus.parsed, (text, result))
        self.assertEqual(result.quantity.value, Decimal(expected))
        self.assertEqual(str(result.quantity.value), expected)

    def test_volume_units(self) -> None:
        cases = (
            ("Молоко 930 мл", "930"),
            ("500 ml", "500"),
            ("500 миллилитров", "500"),
            ("250 милилитров", "250"),
            ("Вино 75 cl", "750"),
            ("Сок 1,5 литра", "1500"),
            ("Вода 0.5 л.", "500"),
            ("5 l", "5000"),
            ("2 lt", "2000"),
            ("2 ltr", "2000"),
            ("0,33 литры", "330"),
            ("0,25 мл", "0.25"),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                self.assert_parsed(text, QuantityKind.volume, expected)

    def test_volume_written_as_word(self) -> None:
        result = self.parser.parse_one("два литра воды", expected_kind=QuantityKind.volume)
        self.assertEqual(result.status, ParseStatus.parsed)
        self.assertEqual(result.quantity.value, Decimal("2000"))
        self.assertIn("number_written_as_word", result.candidates[0].reasons)

    def test_abbreviations_are_not_volume(self) -> None:
        for text in ("Коврик дл. 60 см", "Шланг дл 15 м", "сл. 2 ст", "Стекло л. 3"):
            with self.subTest(text=text):
                result = self.parser.parse_one(text, expected_kind=QuantityKind.volume)
                self.assertEqual(result.status, ParseStatus.not_found)

    def test_single_letter_mass_unit_is_not_reversed(self) -> None:
        result = self.parser.parse_one("г. Москва, 5 шт", expected_kind=QuantityKind.mass)
        self.assertEqual(result.status, ParseStatus.not_found)

    def test_unit_in_field_name(self) -> None:
        self.assert_parsed("Вес, г: 400", QuantityKind.mass, "400")
        self.assert_parsed("Вес, г 400", QuantityKind.mass, "400")
        self.assert_parsed("Объём, л: 1,5", QuantityKind.volume, "1500")
        self.assert_parsed("Объём, мл: 500", QuantityKind.volume, "500")

    def test_huge_numbers_are_ignored(self) -> None:
        cases = (
            ("9" * 30 + " кг", QuantityKind.mass),
            ("1" * 40 + " мл", QuantityKind.volume),
            ("0," + "1" * 40 + " л", QuantityKind.volume),
            ("4601234567890 г", QuantityKind.mass),
            ("1 000 000 000 г", QuantityKind.mass),
        )
        for text, kind in cases:
            with self.subTest(text=text[:20]):
                result = self.parser.parse_one(text, expected_kind=kind)
                self.assertEqual(result.status, ParseStatus.not_found)

    def test_largest_allowed_number(self) -> None:
        self.assert_parsed("999999999,999999 кг", QuantityKind.mass, "999999999999.999")

    def test_digit_group_separators(self) -> None:
        cases = (
            ("Кувшин 1 500 мл", QuantityKind.volume, "1500"),
            ("Мука 1 200 г", QuantityKind.mass, "1200"),
            ("10 000 шт", QuantityKind.count, "10000"),
            ("1 250,5 г", QuantityKind.mass, "1250.5"),
            ("Артикул 12345 500 мл", QuantityKind.volume, "500"),
            ("шт 2 50 грамм", QuantityKind.mass, "50"),
        )
        for text, kind, expected in cases:
            with self.subTest(text=text):
                self.assert_parsed(text, kind, expected)

    def test_regular_space_is_not_digit_group_separator(self) -> None:
        # Real product names from szpt_dataset.csv: grade or number, then weight.
        cases = (
            ("Говядина с костями сорт 2 700г Беларусь", "700"),
            ("МАКАРОНЫ СУЛТАН РОЖКИ 5 400ГР П/П", "400"),
            ("Хлеб Столичный Пекарня №1 400 г ГОСТ #5", "400"),
            ("Капуста белокочанная сорт 1 500г с огорода сочная", "500"),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                self.assert_parsed(text, QuantityKind.mass, expected)

    def test_number_after_bound_unit_is_ignored(self) -> None:
        # Real product names from szpt_dataset.csv.
        cases = (
            ("Бедро куриное замороженное 300г 1 категория", QuantityKind.mass, "300"),
            ("БЕДРО КУРИНОЕ ОТБОРНОЕ 2.5 КГ 2 КАТЕГОРИЯ АЛЕЛЬ", QuantityKind.mass, "2500"),
            ("Задняя нога баранины бескостная с/м ПАКЕТ ~1кг*6", QuantityKind.mass, "1000"),
            ("Мука панировочная Кляр Мидори 1кг/10шт/24мес", QuantityKind.count, "10"),
            ("Удилище Caiman карповое Carpodrome II 3,9м 3,75lbs 2pcs 211819", QuantityKind.count, "2"),
        )
        for text, kind, expected in cases:
            with self.subTest(text=text):
                self.assert_parsed(text, kind, expected)

    def test_label_numbers_are_not_quantities(self) -> None:
        self.assert_parsed("Organic Творог премиум 6% 220 г #5", QuantityKind.mass, "220")
        self.assert_parsed("Кефир диетический 2% 500 мл #4", QuantityKind.volume, "500")
        self.assert_parsed("МАКАРОНЫ РОЖКИ №4 400ГР", QuantityKind.mass, "400")
        for text, kind in (
            ("Говядина с костями для бульона кг #3", QuantityKind.mass),
            ("Фиш Лещ пласт вес. #566 (кг)", QuantityKind.mass),
            ("Хлеб из муки 1 сорта бездрожжевой (шт) #3", QuantityKind.count),
            ("Рожки № 5 кг", QuantityKind.mass),
        ):
            with self.subTest(text=text):
                result = self.parser.parse_one(text, expected_kind=kind)
                self.assertEqual(result.status, ParseStatus.not_found)

    def test_ranges_and_fractions_are_not_auto_accepted(self) -> None:
        for text in ("1/2 л", "0,5-1 л", "Объём 1,5/2 л", "0,5 – 1 л", "250-300 г"):
            with self.subTest(text=text):
                kind = QuantityKind.mass if text.endswith("г") else QuantityKind.volume
                result = self.parser.parse_one(text, expected_kind=kind)
                self.assertEqual(result.status, ParseStatus.low_confidence)
                self.assertIn("number_in_range_or_fraction", result.candidates[0].reasons)

    def test_leading_dash_is_not_a_range(self) -> None:
        self.assert_parsed("- 500 мл", QuantityKind.volume, "500")
        self.assert_parsed("Объём - 500 мл", QuantityKind.volume, "500")

    def test_max_token_distance_bounds(self) -> None:
        with self.assertRaises(ValueError):
            self.parser.extract_all("5 мл", max_token_distance=0)
        candidates = self.parser.extract_all("5 мл", max_token_distance=10**9)
        self.assertEqual([c.quantity.value for c in candidates], [Decimal("5")])

    def test_long_text_is_linear(self) -> None:
        def best_time(repeats: int) -> float:
            text = " ".join(["5 мл"] * repeats)
            timings = []
            for _ in range(3):
                started = time.perf_counter()
                self.parser.extract_all(text)
                timings.append(time.perf_counter() - started)
            return min(timings)

        # Linear growth gives a ratio near 4, quadratic near 16.
        self.assertLess(best_time(20000) / best_time(5000), 8)
        self.assertEqual(len(self.parser.extract_all(" ".join(["5 мл"] * 100))), 100)

    def test_extract_all_binds_numbers_for_every_kind(self) -> None:
        values = {
            (candidate.quantity.kind, candidate.quantity.value)
            for candidate in self.parser.extract_all("Молоко 1 л 950 г 2 шт")
        }
        self.assertEqual(
            values,
            {
                (QuantityKind.volume, Decimal("1000")),
                (QuantityKind.mass, Decimal("950")),
                (QuantityKind.count, Decimal("2")),
            },
        )

    def test_long_unit_reversed_order_still_accepted(self) -> None:
        self.assert_parsed("2 штуки грамм 400", QuantityKind.mass, "400")
        self.assert_parsed("2 штуки грамм 400", QuantityKind.count, "2")

    def test_mixed_quantities(self) -> None:
        cases = (
            ("Молоко 1 л 950 г", QuantityKind.volume, "1000"),
            ("Молоко 1 л 950 г", QuantityKind.mass, "950"),
            ("Банка 1 л 2 шт", QuantityKind.volume, "1000"),
            ("Банка 1 л 2 шт", QuantityKind.count, "2"),
            ("Бутылка 0.5 л, вес 650 г", QuantityKind.volume, "500"),
            ("Бутылка 0.5 л, вес 650 г", QuantityKind.mass, "650"),
            ("500 г 2 шт", QuantityKind.mass, "500"),
            ("500 г 2 шт", QuantityKind.count, "2"),
            ("Дл. 30 см, объём 500 мл", QuantityKind.volume, "500"),
        )
        for text, kind, expected in cases:
            with self.subTest(text=text, kind=kind):
                self.assert_parsed(text, kind, expected)

    def test_not_found(self) -> None:
        for text in ("Объём 0 мл", "Вес не указан", "Объём 500"):
            with self.subTest(text=text):
                result = self.parser.parse_one(text, expected_kind=QuantityKind.volume)
                self.assertEqual(result.status, ParseStatus.not_found)

    def test_existing_examples_unchanged(self) -> None:
        self.assert_parsed("две штуки 50 грамм", QuantityKind.mass, "50")
        self.assert_parsed("две штуки 50 грамм", QuantityKind.count, "2")
        self.assert_parsed("Вес нетто: 0,25 кг", QuantityKind.mass, "250")
        result = self.parser.parse_one("250 г + 100 г в подарок", expected_kind=QuantityKind.mass)
        self.assertEqual(result.status, ParseStatus.ambiguous)


if __name__ == "__main__":
    unittest.main()
