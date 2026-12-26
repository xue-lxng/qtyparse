<div align="center">

# qtyparse

Достаёт массу, объём и количество штук из названий товаров на русском, английском и казахском.
Зависимостей нет, аннотации типов есть.

[![CI](https://github.com/xue-lxng/qtyparse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/xue-lxng/qtyparse/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)

[English](README.md) · **Русский**

<img src="assets/hero.svg" width="760" alt="Молоко 1,5 литра на казахском превращается в 1500 ml, мука 2 кг в 2000 g, orange juice two liters в 2000 ml, 10 яиц на казахском в 10 pcs">

</div>

## Установка

```bash
pip install qtyparse
```

## Быстрый старт

```python
from qtyparse import QuantityKind, QuantityParser

parser = QuantityParser()
result = parser.parse_one("Сүт Milk 1,5 литрлік", expected_kind=QuantityKind.volume)

assert result.status == "parsed"
assert result.quantity.value == 1500
assert result.quantity.unit == "ml"
```

Масса приводится к граммам, объём к миллилитрам, количество к штукам. Значения имеют тип `Decimal`.

## Использование

### `parse_one`

`parse_one` ищет одну величину нужного вида и возвращает статус:

| Статус | Что значит | Пример, если ищем массу |
|---|---|---|
| `parsed` | Значение принято | `Рис 500 г` |
| `not_found` | Величины этого вида нет | `Молоко 1 л` |
| `ambiguous` | У близких кандидатов разные значения | `250 г + 100 г в подарок` |
| `low_confidence` | Лучший кандидат ниже порога | `250-300 г` |

`result.quantity` равно `None` при любом статусе, кроме `parsed`. Отклонённые варианты лежат
в `result.candidates`.

### `extract_all`

`extract_all` возвращает всех кандидатов всех видов, начиная с самых уверенных:

```python
from qtyparse import QuantityParser

candidates = QuantityParser().extract_all("Яйца 10 шт / 600 г")
found = {(str(c.quantity.value), str(c.quantity.unit)) for c in candidates}

assert found == {("10", "pcs"), ("600", "g")}
```

### Уверенность

Уверенность считается по правилам и лежит между 0 и 1. Вероятностью она не является. `parse_one`
принимает значения от 0.85, порог меняется через `auto_accept_threshold`. Что повлияло на оценку,
видно в `reasons` каждого кандидата.

<details>
<summary>Все причины и их влияние</summary>

| Причина | Влияние |
|---|---|
| `adjacent_number_and_unit` | начальная оценка 0.95 |
| `nearby_number_and_unit` | начальная оценка 0.75 |
| `reversed_order` (`грамм 400`) | −0.10 |
| `number_written_as_word` (`два литра`) | −0.08 |
| `number_in_range_or_fraction` (`0,5-1 л`, `1/2 л`, `1½ л`) | −0.20 |
| `number_followed_by_word` (`кг 1 сорт`), только при обратном порядке | −0.10 |
| `separated_by_punctuation` (`дом 5, г. Москва`, `100/кг`) | −0.20 |
| `possible_thousands_separator` (`1,000 г`) | −0.20 |
| `possible_price` (`$1 500 кг`), только перед килограммами и литрами | −0.20 |
| `possible_split_decimal` (`1, 5 л`, `1,000,000,5 г`) | −0.20 |
| `possible_year` (`2020 г.`) | −0.20 |
| `unit_with_trailing_dot` (`0.5 л.`) | −0.03 |
| `expected_dimension_match` | +0.05 |

</details>

## Языки

По умолчанию включены все: `ru`, `en` и `kk`. Чтобы взять только часть, передайте коды:

```python
from qtyparse import QuantityParser

parser = QuantityParser(["ru", "kk"])
```

Можно описать свой язык:

```python
from decimal import Decimal

from qtyparse import Language, QuantityKind, QuantityParser, Unit, UnitDef

german = Language(
    code="de",
    units={"stück": UnitDef(QuantityKind.count, Unit.piece, Decimal(1))},
    numbers={"zwölf": Decimal(12)},
)
result = QuantityParser(["en", german]).parse_one("Zwölf Stück", expected_kind=QuantityKind.count)

assert result.quantity.value == 12
```

Единица или числительное должны быть одним словом из букв, без пробелов и цифр. Единицы пишите
без точки на конце (`stk`, а не `stk.`), в тексте парсер поймёт оба варианта. Письменности
с отдельными знаками для гласных, например хинди и тайская, не поддерживаются.

`QuantityParser` выдаст `ValueError`, если слово нарушает эти правила, если множитель не является
положительным `Decimal` до 1000000000 или если слово в двух включённых языках значит разное.

Из латинских единиц `ru` знает только `ml`, `cl`, `l`, `lt`, `ltr`, `pcs` и `pc`, а `kk` не знает
ни одной. Чтобы читать `500 g` и `5 kg`, добавьте `en`.

## Ограничения

- Мультипаки не перемножаются: `6x200 мл` вернёт 200 мл со статусом `parsed`.
- Обычный пробел не разделяет тысячи: `1 500 г` читается как 500 г, потому что в названиях вроде
  `сорт 2 700 г` первое число означает сорт. `1,500.5 г`, неразрывный и тонкий пробелы работают.
  Апостроф тоже не разделяет тысячи: `1'500 г` читается как 500 г.
- `1,000 г` может значить и 1, и 1000 граммов, поэтому получает `low_confidence`. `1,250 кг`
  читается как 1,25 кг.
- Целые числа от 1900 до 2099 перед `г` похожи на год и получают `low_confidence`. Кратные 50,
  например `2000 г`, и другие годы, например `1812 г.`, по-прежнему считаются граммами.
- `1, 5 л` может значить и 1,5 литра, и два разных числа, поэтому получает `low_confidence`, как и
  `0, 25 л`. `1, 25 л` похоже на перечисление, как `Набор 6, 500 г`, и читается как 25 литров.
- `$1 500 кг` получает `low_confidence`: 500 может быть частью цены. `$10 500 г` читается как 500 г.
- Адрес со скобкой, например `д. 5 (г. Москва)`, читается как 5 граммов.
- Диапазоны словами не распознаются: `от 5 до 10 кг` читается как 10 кг.
- Вес в двух единицах не складывается: `1 кг 500 г` получает `ambiguous`.
- Число после единицы и перед словом, как в `кг 1 сорт`, получает `low_confidence`. То же будет
  с `г 400 Беларусь`, а с двоеточием, `г: 400 Беларусь`, значение принимается.
- `5G` в названии телефона читается как 5 граммов, а размер в `Футболка L 48` как 48 литров.
- Миллиграммы, унции и фунты не поддерживаются.
- Длина текста не ограничена. Обрезайте недоверенный текст до разбора, например до 1000 символов,
  и не давайте пользователям менять `max_token_distance`: большие значения замедляют разбор длинных
  текстов.

## Как помочь

Если название разбирается неверно, пришлите его в
[issue](https://github.com/xue-lxng/qtyparse/issues/new/choose).
Как добавить язык или исправить правило, написано в [CONTRIBUTING.md](CONTRIBUTING.md) (на английском).

До версии 1.0 API может меняться в минорных версиях. Изменения записаны в [CHANGELOG.md](CHANGELOG.md).

## Лицензия

[MIT](LICENSE)
