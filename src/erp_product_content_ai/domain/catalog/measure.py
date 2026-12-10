"""Measures: read ERP values ("50mm", "0,05 m", "1,2 kg") and convert them.

Accepted input: a number, optional spaces, and a unit of the attribute's
kind, e.g. ``"50mm"``, ``"5 cm"``, ``"0,05m"``, ``"1,2 kg"``, ``"350ml"``,
``"1 L"``. Decimal comma and decimal point are both accepted; units ignore case.

Everything else raises :class:`UnitError` and the caller reports
``unit_unknown`` without inventing a value. In particular:

- no unit (``"50"`` or the number ``50``): the unit cannot be guessed, unless
  the caller passes a ``default_unit`` taken from the ERP label itself
  (``"Conteúdo líquido (ml)"``);
- unit of another kind (``"5 kg"`` for a width) or an unknown unit (``"2 pol"``);
- ambiguous thousands/decimal separator: one ``.`` or ``,`` followed by exactly
  three digits (``"1.200 g"``, ``"1,500 kg"``) may be 1.2 or 1200 depending on
  the locale. ``"0,050 m"`` is not ambiguous (a thousands group never follows 0);
- several numbers (``"10 x 20 cm"``, ``"10-20 cm"``), negatives, zero, booleans.

Conversion uses ``Decimal``, so ``0,05 m`` is exactly ``5`` cm. Whole results
come back as ``int`` (``350`` ml), the rest as ``float`` (``5.5`` cm).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from erp_product_content_ai.domain.catalog.attribute import AttributeKind, AttributeValue

# Factor to a base unit per kind (length: mm, mass: mg, volume: ml).
# Unit names: SI symbols plus their Portuguese words. "gr" and "lt" are common
# informal abbreviations in Brazilian catalogs. ASSUMPTION: alias list chosen by
# the project, no research source.
_UNITS: dict[AttributeKind, dict[str, Decimal]] = {
    AttributeKind.LENGTH: {
        "mm": Decimal(1),
        "milimetro": Decimal(1),
        "milímetro": Decimal(1),
        "cm": Decimal(10),
        "centimetro": Decimal(10),
        "centímetro": Decimal(10),
        "m": Decimal(1000),
        "metro": Decimal(1000),
    },
    AttributeKind.MASS: {
        "mg": Decimal(1),
        "miligrama": Decimal(1),
        "g": Decimal(1000),
        "gr": Decimal(1000),
        "grama": Decimal(1000),
        "kg": Decimal(1_000_000),
        "quilo": Decimal(1_000_000),
        "quilograma": Decimal(1_000_000),
    },
    AttributeKind.VOLUME: {
        "ml": Decimal(1),
        "mililitro": Decimal(1),
        "l": Decimal(1000),
        "lt": Decimal(1000),
        "litro": Decimal(1000),
    },
}

_MEASURE = re.compile(r"^(?P<number>\d[\d.,]*)\s*(?P<unit>[^\W\d_]+)?$")
_NUMBER = re.compile(r"^\d+(?:[.,]\d+)*$")


class UnitErrorReason(StrEnum):
    """Why a value could not be read as a measure (the ``reason`` of ``unit_unknown``)."""

    NOT_A_NUMBER = "not_a_number"
    MIXED_SEPARATORS = "mixed_separators"
    AMBIGUOUS_SEPARATOR = "ambiguous_separator"
    BAD_GROUPING = "bad_grouping"
    NOT_A_MEASURE = "not_a_measure"
    NO_UNIT = "no_unit"
    WRONG_UNIT = "wrong_unit"
    NOT_POSITIVE = "not_positive"


class UnitError(ValueError):
    """The value cannot be read as a measure of the expected kind."""

    def __init__(self, message: str, reason: UnitErrorReason) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class Measure:
    """Value object: a positive quantity in the catalog's canonical unit (cm, g, ml)."""

    value: int | float
    unit: str


def unit_factor(kind: AttributeKind, unit: str) -> Decimal | None:
    """Factor of ``unit`` to the base unit of ``kind``; None if not a unit of that kind."""
    name = unit.casefold()
    table = _UNITS.get(kind, {})
    if name in table:
        return table[name]
    if name.endswith("s") and name[:-1] in table and len(name) > 3:  # plural words
        return table[name[:-1]]
    return None


def parse_number(text: str) -> Decimal:
    """Parse ``"1,2"``, ``"1.2"``, ``"1.234,5"`` or ``"1,234.5"`` into a Decimal."""
    if not _NUMBER.match(text):
        raise UnitError(f"not a number: {text!r}", UnitErrorReason.NOT_A_NUMBER)
    seps = [c for c in text if c in ".,"]
    if not seps:
        return Decimal(text)
    decimal_sep = seps[-1]
    integer, _, fraction = text.rpartition(decimal_sep)
    if len(set(seps)) == 2:  # "1.234,5" or "1,234.5": the last one is the decimal
        if decimal_sep in integer:
            raise UnitError(f"mixed separators: {text!r}", UnitErrorReason.MIXED_SEPARATORS)
        thousands_sep = "," if decimal_sep == "." else "."
        return _join_groups(integer, thousands_sep) + Decimal(f"0.{fraction}")
    if len(seps) > 1:  # "1.234.567": thousands only
        return _join_groups(text, decimal_sep)
    if len(fraction) == 3 and integer != "0":
        raise UnitError(
            f"ambiguous separator, thousands or decimal: {text!r}",
            UnitErrorReason.AMBIGUOUS_SEPARATOR,
        )
    return Decimal(f"{integer}.{fraction}")


def _join_groups(text: str, sep: str) -> Decimal:
    head, *groups = text.split(sep)
    if not head or len(head) > 3 or any(len(g) != 3 for g in groups):
        raise UnitError(f"badly grouped thousands: {text!r}", UnitErrorReason.BAD_GROUPING)
    return Decimal(head + "".join(groups))


def to_canonical(
    raw: AttributeValue,
    kind: AttributeKind,
    unit: str,
    *,
    default_unit: str | None = None,
) -> Measure:
    """Convert ``raw`` to the catalog's canonical ``unit`` for ``kind``.

    ``default_unit`` applies only to values with no unit at all.
    Raises UnitError when the value cannot be read without guessing.
    """
    target = unit_factor(kind, unit)
    if target is None:  # catalog misconfiguration, not a data issue
        raise ValueError(f"{unit!r} is not a {kind.value} unit")

    if isinstance(raw, bool):
        raise UnitError(f"not a measure: {raw!r}", UnitErrorReason.NOT_A_MEASURE)
    if isinstance(raw, int | float):
        number, source = Decimal(str(raw)), None
    else:
        text = " ".join(str(raw).split())
        match = _MEASURE.match(text)
        if match is None:
            raise UnitError(
                f"not a single number with a unit: {text!r}", UnitErrorReason.NOT_A_MEASURE
            )
        number, source = parse_number(match["number"]), match["unit"]

    source = source or default_unit
    if source is None:
        raise UnitError(f"no unit in {raw!r}", UnitErrorReason.NO_UNIT)
    factor = unit_factor(kind, source)
    if factor is None:
        raise UnitError(f"{source!r} is not a {kind.value} unit", UnitErrorReason.WRONG_UNIT)
    if number <= 0:
        raise UnitError(f"measure must be positive: {raw!r}", UnitErrorReason.NOT_POSITIVE)

    converted = (number * factor / target).normalize()
    value: int | float = (
        int(converted) if converted == converted.to_integral() else float(converted)
    )
    return Measure(value=value, unit=unit)
