import importlib

import pytest

from qtyparse import QuantityKind, QuantityParser
from qtyparse.languages import LANGUAGES
from tests.helpers import Case, assert_parsed


def load_cases(code: str) -> tuple[Case, ...]:
    cases: tuple[Case, ...] = importlib.import_module(f"tests.languages.{code}").CASES
    return cases


ALL_CASES = [(code, *case) for code in LANGUAGES for case in load_cases(code)]


@pytest.mark.parametrize("code", LANGUAGES)
def test_cases_cover_every_kind(code: str) -> None:
    assert {kind for _, kind, _ in load_cases(code)} == set(QuantityKind)


@pytest.mark.parametrize(("code", "text", "kind", "expected"), ALL_CASES)
def test_language_alone(code: str, text: str, kind: QuantityKind, expected: str) -> None:
    assert_parsed(QuantityParser([code]), text, kind, expected)


@pytest.mark.parametrize(("code", "text", "kind", "expected"), ALL_CASES)
def test_with_all_languages(
    parser: QuantityParser, code: str, text: str, kind: QuantityKind, expected: str
) -> None:
    assert_parsed(parser, text, kind, expected)
