import unittest
from decimal import Decimal

from qtyparse import Language, ParseStatus, QuantityKind, QuantityParser, Unit, UnitDef

MASS, VOLUME, COUNT = QuantityKind.mass, QuantityKind.volume, QuantityKind.count


class LanguagesTest(unittest.TestCase):
    def check(self, parser: QuantityParser, cases) -> None:
        for text, kind, expected in cases:
            with self.subTest(text=text, kind=kind):
                result = parser.parse_one(text, expected_kind=kind)
                self.assertEqual(result.status, ParseStatus.parsed, result)
                self.assertEqual(str(result.quantity.value), expected)

    def check_not_found(self, parser: QuantityParser, cases) -> None:
        for text, kind in cases:
            with self.subTest(text=text):
                result = parser.parse_one(text, expected_kind=kind)
                self.assertEqual(result.status, ParseStatus.not_found, result)

    def test_english(self) -> None:
        self.check(QuantityParser(["en"]), (
            ("Rice 500 g", MASS, "500"),
            ("Rice 5KG", MASS, "5000"),
            ("250 grams of butter", MASS, "250"),
            ("Milk 1 liter", VOLUME, "1000"),
            ("Milk 1.5 litres", VOLUME, "1500"),
            ("Cola 330ml", VOLUME, "330"),
            ("two liters of water", VOLUME, "2000"),
            ("Eggs, ten pieces", COUNT, "10"),
        ))

    def test_kazakh(self) -> None:
        self.check(QuantityParser(["kk"]), (
            ("Сүт 1 литр", VOLUME, "1000"),
            ("Сүт 1,5 литрлік", VOLUME, "1500"),
            ("Су 0,5 л-лік", VOLUME, "500"),
            ("Ұн 2 келі", MASS, "2000"),
            ("Ұн 2 келілік қап", MASS, "2000"),
            ("Шай 500 грамдық", MASS, "500"),
            ("Күріш 900 г", MASS, "900"),
            ("Жұмыртқа 10 дана", COUNT, "10"),
            ("Жұмыртқа 10 даналық", COUNT, "10"),
            ("он дана", COUNT, "10"),
            ("ТӨРТ ЛИТР СУ", VOLUME, "4000"),
        ))

    def test_words_are_not_split_at_unknown_letters(self) -> None:
        for text in ("5 гүл", "3 гүлқайыр", "2 gâteaux", "5 lö"):
            with self.subTest(text=text):
                self.assertEqual(QuantityParser().extract_all(text), ())

    def test_mixed_languages_in_one_name(self) -> None:
        self.check(QuantityParser(), (
            ("Сүт Milk Молоко 1 л", VOLUME, "1000"),
            ("Жұмыртқа Eggs 10 дана / 600 g", COUNT, "10"),
            ("Жұмыртқа Eggs 10 дана / 600 g", MASS, "600"),
            ("екі liters", VOLUME, "2000"),
        ))

    def test_only_selected_languages_are_used(self) -> None:
        self.check_not_found(QuantityParser(["ru"]), (("Ұн 2 келі", MASS), ("Rice 5 kg", MASS)))
        self.check_not_found(QuantityParser(["en"]), (("Мука 2 кг", MASS),))
        self.check(QuantityParser("kk"), (("Ұн 2 келі", MASS, "2000"),))

    def test_custom_language(self) -> None:
        german = Language(
            code="de",
            units={"Stück": UnitDef(COUNT, Unit.piece, Decimal(1))},
            numbers={"zwölf": Decimal(12)},
        )
        self.check(QuantityParser([german, "en"]), (
            ("Eier 6 Stück", COUNT, "6"),
            ("zwölf STÜCK", COUNT, "12"),
            ("Mehl 1 kg", MASS, "1000"),
        ))

    def test_conflicting_words_are_rejected(self) -> None:
        other = Language(code="xx", units={"г": UnitDef(COUNT, Unit.piece, Decimal(1))})
        with self.assertRaisesRegex(ValueError, "'г'.*'xx'"):
            QuantityParser(["ru", other])
        with self.assertRaises(ValueError):
            QuantityParser(["ru", Language(code="xx", units={}, numbers={"два": Decimal(3)})])
        with self.assertRaises(ValueError):
            QuantityParser(["ru", Language(code="xx", units={}, numbers={"кг": Decimal(3)})])

    def test_invalid_languages(self) -> None:
        with self.assertRaisesRegex(ValueError, "'fr'.*ru, en, kk"):
            QuantityParser(["fr"])
        with self.assertRaises(ValueError):
            QuantityParser([])


if __name__ == "__main__":
    unittest.main()
