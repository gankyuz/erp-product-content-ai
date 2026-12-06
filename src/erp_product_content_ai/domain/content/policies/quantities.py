"""Numbers and measures written in a text, compared with the source data (RN-02).

A quantity is a number, optionally followed by a unit word (``"350 ml"``,
``"0,35 litro"``, ``"1 kg"``). When the unit is a known length, mass or volume
unit, the quantity is read as a :class:`Measure` in the base unit of its kind
(mm, mg, ml), so ``"0,35 l"`` and ``"350 ml"`` are the same measure.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from erp_product_content_ai.domain.catalog import (
    Attribute,
    AttributeKind,
    Measure,
    Product,
    UnitError,
    to_canonical,
    unit_factor,
)

_QUANTITY = re.compile(r"(?P<number>\d+(?:[.,]\d+)?)(?:\s?(?P<unit>[^\W\d_]+))?")
_BASE_UNIT = {AttributeKind.LENGTH: "mm", AttributeKind.MASS: "mg", AttributeKind.VOLUME: "ml"}


@dataclass(frozen=True)
class Quantity:
    text: str  # as written: "0,35 litro", "500", "100"
    number: float
    measure: Measure | None  # in the base unit of its kind; None without a known unit


def kind_of(unit: str) -> AttributeKind | None:
    return next((k for k in _BASE_UNIT if unit_factor(k, unit) is not None), None)


def _measure(value: object, unit: str) -> Measure | None:
    kind = kind_of(unit)
    if kind is None or isinstance(value, bool) or not isinstance(value, str | int | float):
        return None
    try:
        return to_canonical(value, kind, _BASE_UNIT[kind], default_unit=unit)
    except UnitError:
        return None


def quantities(text: str) -> Iterator[Quantity]:
    for match in _QUANTITY.finditer(text):
        number, unit = match["number"], match["unit"]
        measure = _measure(f"{number} {unit}", unit) if unit else None
        written = match.group(0) if measure is not None else number
        yield Quantity(text=written, number=float(number.replace(",", ".")), measure=measure)


def attribute_measure(attribute: Attribute) -> Measure | None:
    """The measure of a canonical measure attribute (``350`` ``ml``), in base units."""
    return _measure(attribute.value, attribute.unit) if attribute.unit else None


@dataclass(frozen=True)
class SourceQuantities:
    """Every number and measure the source data allows the text to cite."""

    numbers: frozenset[float]
    measures: frozenset[Measure]

    @classmethod
    def of(cls, product: Product) -> SourceQuantities:
        texts = [product.name, *(str(a.value) for a in product.attributes)]
        found = [q for t in texts for q in quantities(t)]
        measures = {q.measure for q in found if q.measure is not None}
        measures |= {m for a in product.attributes if (m := attribute_measure(a)) is not None}
        return cls(numbers=frozenset(q.number for q in found), measures=frozenset(measures))

    def allows(self, quantity: Quantity) -> bool:
        """A measure must match a source measure of its kind, in any unit; a bare
        number (or a measure of a kind the source does not have) must be a number
        of the source."""
        m = quantity.measure
        if m is not None and any(s.unit == m.unit for s in self.measures):
            return m in self.measures
        return quantity.number in self.numbers
