# Contributing

Issues and pull requests are welcome in English and Russian.

## Setup

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/xue-lxng/qtyparse
cd qtyparse
uv sync
uv run pre-commit install
```

CI runs these checks:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov
```

## Fix a name that parses wrong

1. Add the name to a test. If a word is missing from a vocabulary, use the table in
   `tests/languages/<code>.py`. If a rule is wrong, use `tests/test_parser.py`.
2. Run `uv run pytest` and check that the new case fails.
3. Fix the code:
   - `src/qtyparse/languages/` has the words;
   - `src/qtyparse/_tokenizer.py` finds numbers and units;
   - `src/qtyparse/parser.py` pairs them;
   - `src/qtyparse/_scoring.py` sets the confidence.

Real product names make the best test cases.

## Add a language

The example adds German.

1. Create `src/qtyparse/languages/de.py`:

   ```python
   """German vocabulary."""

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

   GERMAN = Language(
       code="de",
       units={
           **aliases(GRAM, "g gramm"),
           **aliases(KILOGRAM, "kg kilogramm"),
           **aliases(MILLILITER, "ml milliliter"),
           **aliases(LITER, "l liter"),
           **aliases(PIECE, "stk stück"),
       },
       numbers=number_words("null ein/eine/eins zwei drei vier fünf sechs sieben acht neun zehn"),
   )
   ```

   `number_words` counts from zero. A slash separates forms of the same number.

2. Import `GERMAN` in `src/qtyparse/languages/__init__.py` and add it to `LANGUAGES`.

3. Create `tests/languages/de.py` with at least one case for each kind:

   ```python
   from tests.helpers import COUNT, MASS, VOLUME, Case

   CASES: tuple[Case, ...] = (
       ("Mehl 500 g", MASS, "500"),
       ("Milch 1,5 Liter", VOLUME, "1500"),
       ("Eier 10 Stück", COUNT, "10"),
   )
   ```

   The third value is the expected amount in grams, milliliters or pieces.

4. Run the checks. The tests try every case with the new language alone and with all languages
   together. If a word already has another meaning, `QuantityParser` raises `ValueError` and names it.

5. Add the language to both READMEs and to `CHANGELOG.md`.

## Release

For maintainers.

1. Set the version in `pyproject.toml`, run `uv lock` and date the entry in `CHANGELOG.md`.
   To update the pinned build backend, run:

   ```bash
   echo "hatchling>=1.27" | uv pip compile - --universal --python-version 3.11 --generate-hashes \
     --no-header --upgrade -o build-constraints.txt
   ```

2. Merge to `main`, then push a tag: `git tag v0.1.0 && git push origin v0.1.0`.

The release workflow checks that the tagged commit is on `main` and publishes to PyPI. Before the first release, add a
[pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) on PyPI
with owner `xue-lxng`, repository `qtyparse`, workflow `release.yml` and environment `pypi`.
