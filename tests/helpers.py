from qtyparse import ParseStatus, QuantityKind, QuantityParser

MASS, VOLUME, COUNT = QuantityKind.mass, QuantityKind.volume, QuantityKind.count

Case = tuple[str, QuantityKind, str]


def assert_parsed(parser: QuantityParser, text: str, kind: QuantityKind, expected: str) -> None:
    result = parser.parse_one(text, expected_kind=kind)
    assert result.status is ParseStatus.parsed
    assert result.quantity is not None
    assert str(result.quantity.value) == expected


def assert_status(
    parser: QuantityParser, text: str, kind: QuantityKind, status: ParseStatus
) -> None:
    result = parser.parse_one(text, expected_kind=kind)
    assert result.status is status
    assert result.quantity is None
