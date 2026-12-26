<div align="center">

# qtyparse

Extracts mass, volume and count from product names in Russian, English and Kazakh.
It has type hints and no dependencies.

[![CI](https://github.com/xue-lxng/qtyparse/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/xue-lxng/qtyparse/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](https://github.com/xue-lxng/qtyparse/blob/main/LICENSE)

**English** · [Русский](https://github.com/xue-lxng/qtyparse/blob/main/README.ru.md)

<img src="https://raw.githubusercontent.com/xue-lxng/qtyparse/main/assets/hero.svg" width="760" alt="Milk 1.5 liters in Kazakh becomes 1500 ml, flour 2 kg in Russian becomes 2000 g, orange juice two liters becomes 2000 ml, 10 eggs in Kazakh becomes 10 pcs">

</div>

## Installation

```bash
pip install qtyparse
```

## Quick start

```python
from qtyparse import QuantityKind, QuantityParser

parser = QuantityParser()
result = parser.parse_one("Сүт Milk 1,5 литрлік", expected_kind=QuantityKind.volume)

assert result.status == "parsed"
assert result.quantity.value == 1500
assert result.quantity.unit == "ml"
```

Mass is converted to grams, volume to milliliters, count to pieces. Values are `Decimal`.

## Usage

### `parse_one`

`parse_one` looks for one quantity of the kind you ask for and returns a status:

| Status | Meaning | Example, asking for mass |
|---|---|---|
| `parsed` | One value was accepted | `Rice 500 g` |
| `not_found` | No quantity of this kind | `Milk 1 l` |
| `ambiguous` | Close candidates have different values | `250 g + 100 g free` |
| `low_confidence` | The best candidate is below the threshold | `250-300 g` |

`result.quantity` is `None` unless the status is `parsed`. The rejected options are in
`result.candidates`.

### `extract_all`

`extract_all` returns every candidate of every kind, most confident first:

```python
from qtyparse import QuantityParser

candidates = QuantityParser().extract_all("Eggs 10 pcs / 600 g")
found = {(str(c.quantity.value), str(c.quantity.unit)) for c in candidates}

assert found == {("10", "pcs"), ("600", "g")}
```

### Confidence

Confidence is a heuristic score from 0 to 1, not a probability. `parse_one` accepts 0.85 and above;
change this with `auto_accept_threshold`. Each candidate lists what affected its score in `reasons`.

<details>
<summary>All reasons and their effect</summary>

| Reason | Effect |
|---|---|
| `adjacent_number_and_unit` | starts at 0.95 |
| `nearby_number_and_unit` | starts at 0.75 |
| `reversed_order` (`грамм 400`) | −0.10 |
| `number_written_as_word` (`two liters`) | −0.08 |
| `number_in_range_or_fraction` (`0.5-1 l`, `1/2 l`, `1½ l`) | −0.20 |
| `number_followed_by_word` (`kg 1 grade`), only in reversed order | −0.10 |
| `separated_by_punctuation` (`item 700, pcs`, `100/kg`) | −0.20 |
| `possible_thousands_separator` (`1,000 g`) | −0.20 |
| `possible_price` (`$1 500 kg`), only before kilograms and liters | −0.20 |
| `possible_split_decimal` (`1, 5 l`, `1,000,000,5 g`) | −0.20 |
| `possible_year` (`2020 г.`) | −0.20 |
| `unit_with_trailing_dot` (`0.5 л.`) | −0.03 |
| `expected_dimension_match` | +0.05 |

</details>

## Languages

`ru`, `en` and `kk` are all enabled by default. To use some of them, pass their codes:

```python
from qtyparse import QuantityParser

parser = QuantityParser(["ru", "kk"])
```

You can also define your own language:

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

Units and numbers must be single words of letters, without spaces or digits. Write units without a
trailing dot (`stk`, not `stk.`); the parser accepts both forms in text. Scripts with
combining vowel signs, such as Hindi and Thai, are not supported.

`QuantityParser` raises `ValueError` if a word breaks these rules, if a multiplier is not a positive
`Decimal` up to 1000000000, or if a word means different things in two enabled languages.

Of the Latin units, `ru` knows only `ml`, `cl`, `l`, `lt`, `ltr`, `pcs` and `pc`, and `kk` knows none.
Add `en` to read `500 g` or `5 kg`.

## Limitations

- Multipacks are not multiplied. `6x200 ml` returns 200 ml with the status `parsed`.
- A regular space does not group digits: `1 500 г` is read as 500 g, because in names like
  `сорт 2 700 г` the first number is a grade. `1,500.5 g` and a non-breaking or thin space work.
  An apostrophe does not group digits either: `1'500 g` is read as 500 g.
- `1,000 g` may be 1 or 1000 grams, so it gets `low_confidence`. `1,250 kg` is read as 1.25 kg.
- Whole numbers from 1900 to 2099 before `г` may be years and get `low_confidence`. Multiples of 50,
  such as `2000 г`, and other years, such as `1812 г.`, are still read as grams.
- `1, 5 l` may be 1.5 liters or two numbers, so it gets `low_confidence`, and so does `0, 25 l`.
  `1, 25 l` looks like a list, as in `Pack of 6, 500 g`, and is read as 25 liters.
- `$1 500 kg` gets `low_confidence`, because 500 may belong to the price. `$10 500 g` is read as 500 g.
- An address with a bracket, such as `д. 5 (г. Москва)`, is read as 5 grams.
- Ranges in words are not recognized: `5 to 10 kg` is read as 10 kg.
- Weights in two units are not added up: `1 kg 500 g` is `ambiguous`.
- A number after a unit and before a word, as in `kg 1 grade`, gets `low_confidence`. So does
  `g 400 Belarus`; with a colon, `g: 400 Belarus`, it is accepted.
- `5G` in a phone name is read as 5 grams, and the clothing size in `T-shirt L 48` as 48 liters.
- Milligrams, ounces and pounds are not supported.
- Input length is not limited. Cut untrusted text before parsing, for example to 1000 characters,
  and do not let users set `max_token_distance`: large values are slow on long texts.

## Contributing

A product name that parses wrong is already a useful
[issue](https://github.com/xue-lxng/qtyparse/issues/new/choose).
[CONTRIBUTING.md](https://github.com/xue-lxng/qtyparse/blob/main/CONTRIBUTING.md) explains how to add a language or fix a rule.

Until 1.0, minor versions may change the API. Changes are listed in [CHANGELOG.md](https://github.com/xue-lxng/qtyparse/blob/main/CHANGELOG.md).

## License

[MIT](https://github.com/xue-lxng/qtyparse/blob/main/LICENSE)
