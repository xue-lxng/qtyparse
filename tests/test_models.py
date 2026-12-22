import importlib
import importlib.metadata
import importlib.resources
import json
import pickle

import pytest

import qtyparse
from qtyparse import QuantityKind, QuantityParser, Reason


def test_reason_behaves_like_a_string() -> None:
    assert Reason("unit_with_trailing_dot") == "unit_with_trailing_dot"
    assert json.dumps([Reason.reversed_order]) == '["reversed_order"]'


def test_trailing_dot_reason() -> None:
    candidate = QuantityParser().extract_all("Вода 0.5 л.")[0]
    assert Reason.unit_with_trailing_dot in candidate.reasons
    assert all(isinstance(reason, Reason) for reason in candidate.reasons)


def test_result_survives_pickling() -> None:
    result = QuantityParser().parse_one("Молоко 1 л", expected_kind=QuantityKind.volume)
    assert pickle.loads(pickle.dumps(result)) == result


def test_package_is_typed() -> None:
    assert importlib.resources.files("qtyparse").joinpath("py.typed").is_file()


def test_version_matches_metadata() -> None:
    assert qtyparse.__version__ == importlib.metadata.version("qtyparse")


def test_version_without_installed_package(monkeypatch: pytest.MonkeyPatch) -> None:
    def not_installed(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    with monkeypatch.context() as patch:
        patch.setattr(importlib.metadata, "version", not_installed)
        importlib.reload(qtyparse)
        version = qtyparse.__version__
    importlib.reload(qtyparse)
    assert version == "0+unknown"
