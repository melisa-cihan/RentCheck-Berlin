import pytest

from mietcheck.collector.parsing import clean_text, parse_german_number, pseudonymise


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1.349 €", 1349.0),
        ("59,5 m²", 59.5),
        ("Kaltmiete 1.234,56 €", 1234.56),
        ("2 Zi.", 2.0),
        ("12.000.000", 12_000_000.0),
        ("keine Angabe", None),
        (None, None),
    ],
)
def test_parse_german_number(text: str | None, expected: float | None) -> None:
    assert parse_german_number(text) == expected


def test_clean_text_collapses_whitespace() -> None:
    assert clean_text("  a \n\t b  ") == "a b"


def test_pseudonymise_is_stable_and_not_reversible() -> None:
    assert pseudonymise("123") == pseudonymise("123")
    assert pseudonymise("123") != "123"
    assert pseudonymise(None) is None
