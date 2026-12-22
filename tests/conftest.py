import pytest

from qtyparse import QuantityParser


@pytest.fixture(scope="session")
def parser() -> QuantityParser:
    return QuantityParser()
