"""Measures are converted to the catalog's canonical unit, never guessed."""

from __future__ import annotations

from decimal import Decimal

import pytest

from erp_product_content_ai.domain import AttributeValue
from erp_product_content_ai.domain.catalog import AttributeKind
from erp_product_content_ai.normalization import Measure, UnitError, parse_number, to_canonical

LENGTH, MASS, VOLUME = AttributeKind.LENGTH, AttributeKind.MASS, AttributeKind.VOLUME


@pytest.mark.parametrize(
    ("raw", "kind", "unit", "expected"),
    [
        # the cases required by the T04 card
        ("50mm", LENGTH, "cm", Measure(5, "cm")),
        ("5 cm", LENGTH, "cm", Measure(5, "cm")),
        ("0,05m", LENGTH, "cm", Measure(5, "cm")),
        ("1,2 kg", MASS, "g", Measure(1200, "g")),
        ("350ml", VOLUME, "ml", Measure(350, "ml")),
        ("1 L", VOLUME, "ml", Measure(1000, "ml")),
        # decimal point and comma, with and without space
        ("1.2 kg", MASS, "g", Measure(1200, "g")),
        ("1,2kg", MASS, "g", Measure(1200, "g")),
        ("0.05 m", LENGTH, "cm", Measure(5, "cm")),
        ("1,5 L", VOLUME, "ml", Measure(1500, "ml")),
        ("55mm", LENGTH, "cm", Measure(5.5, "cm")),
        ("12,5 cm", LENGTH, "cm", Measure(12.5, "cm")),
        # case, plural words, extra and non-breaking spaces
        ("350 ML", VOLUME, "ml", Measure(350, "ml")),
        ("2 litros", VOLUME, "ml", Measure(2000, "ml")),
        ("500 gramas", MASS, "g", Measure(500, "g")),
        ("  20 cm ", LENGTH, "cm", Measure(20, "cm")),
        ("250 mg", MASS, "g", Measure(0.25, "g")),
        # thousands separators that cannot be read two ways
        ("1.234,5 g", MASS, "g", Measure(1234.5, "g")),
        ("1,234.5 g", MASS, "g", Measure(1234.5, "g")),
        ("1.000.000 mg", MASS, "g", Measure(1000, "g")),
        ("0,050 m", LENGTH, "cm", Measure(5, "cm")),
    ],
)
def test_converts_to_canonical_unit(
    raw: str, kind: AttributeKind, unit: str, expected: Measure
) -> None:
    assert to_canonical(raw, kind, unit) == expected


def test_conversion_is_exact() -> None:
    # 0.05 * 100 in float is 5.000000000000001; the result must be exactly 5
    measure = to_canonical("0,05 m", LENGTH, "cm")
    assert measure.value == 5
    assert isinstance(measure.value, int)


@pytest.mark.parametrize(
    "raw",
    [
        "50",  # no unit: mm? cm? cannot guess
        50,  # number from the ERP, no unit
        12.5,
        "5 kg",  # unit of another kind
        "2 pol",  # unknown unit
        "1.200 g",  # 1.2 or 1200?
        "1,500 kg",
        "10 x 20 cm",  # several numbers
        "10-20 cm",
        "-5 cm",
        "0 cm",
        "cinco cm",
        "1,2,3 cm",  # badly grouped
        "1.2,345.6 cm",  # mixed separators
        True,
        "",
    ],
)
def test_unreadable_or_ambiguous_measure_raises(raw: AttributeValue) -> None:
    with pytest.raises(UnitError):
        to_canonical(raw, LENGTH, "cm")


def test_bare_number_uses_unit_from_the_erp_label_when_given() -> None:
    assert to_canonical("350", VOLUME, "ml", default_unit="ml") == Measure(350, "ml")
    assert to_canonical(0.5, VOLUME, "ml", default_unit="L") == Measure(500, "ml")


def test_explicit_unit_wins_over_label_unit() -> None:
    assert to_canonical("1 L", VOLUME, "ml", default_unit="ml") == Measure(1000, "ml")


def test_catalog_unit_of_wrong_kind_is_a_configuration_error() -> None:
    with pytest.raises(ValueError, match="not a length unit"):
        to_canonical("5 cm", LENGTH, "g")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("12", "12"), ("1,2", "1.2"), ("1.2", "1.2"), ("1.234,56", "1234.56"), ("0,005", "0.005")],
)
def test_parse_number(text: str, expected: str) -> None:
    assert parse_number(text) == Decimal(expected)
