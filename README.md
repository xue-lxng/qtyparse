# qtyparse

Достаёт массу, объём и количество штук из названий товаров на русском, английском и казахском.
Python 3.11+, без зависимостей.

```python
from qtyparse import QuantityKind, QuantityParser

parser = QuantityParser()
result = parser.parse_one("Сүт Milk 1,5 литрлік", expected_kind=QuantityKind.volume)
result.status          # ParseStatus.parsed
result.quantity.value  # Decimal("1500")
result.quantity.unit   # Unit.milliliter
```

Масса приводится к граммам, объём к миллилитрам, количество к штукам.

- `parse_one(text, expected_kind=...)` возвращает одно значение и статус: `parsed`, `not_found`,
  `ambiguous` (несколько близких вариантов) или `low_confidence`.
- `extract_all(text)` возвращает всех кандидатов с уверенностью и причинами.

Уверенность — эвристическая оценка, а не вероятность.

## Языки

По умолчанию включены все: `ru`, `en`, `kk`. Набор можно сузить:

```python
QuantityParser(["ru", "kk"])
```

Свой язык:

```python
from decimal import Decimal
from qtyparse import Language, QuantityKind, QuantityParser, Unit, UnitDef

german = Language(
    code="de",
    units={"stück": UnitDef(QuantityKind.count, Unit.piece, Decimal(1))},
    numbers={"zwölf": Decimal(12)},
)
QuantityParser(["en", german])
```

Чтобы добавить язык в библиотеку, создайте модуль в `src/qtyparse/languages/`, добавьте его в `LANGUAGES`
и напишите тесты. Если слово в двух языках значит разное, `QuantityParser` выдаст `ValueError`.

## Ограничения

- Унции и фунты не поддерживаются.
- Мультипаки («6x200 мл») не перемножаются.
- Обозначения моделей с `G` похожи на граммы: `5G` читается как 5 г.

## Разработка

```bash
pip install -e .
python -m unittest discover -s tests -t .
python benchmarks/bench.py --quick [--dataset names.csv]
```
