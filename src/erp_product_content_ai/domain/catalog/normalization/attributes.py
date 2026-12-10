"""Map ERP attribute names to catalog keys and clean their values.

- Names are matched against the ``labels`` of ``config/catalog.yaml``,
  ignoring case and extra spaces (``CatalogRules.key_for_label``).
- Empty values (``None``, ``""``, blanks, and ``False``, which is how Odoo
  returns an empty field) are dropped silently: the completeness check reports
  them as missing.
- Unknown names produce ``unknown_attribute`` (warning) and the value is
  dropped. It is not passed on under a made-up key: the generator only sees
  attributes the catalog defines, and the fix is to add the label to the catalog.
- Text values are trimmed and inner whitespace collapsed; case is kept (brands).
  Numbers become text (``7891234567890`` -> ``"7891234567890"``). ``True`` is
  not a text value and becomes ``invalid_value``.
- Measures go through :mod:`.units`; failures become ``unit_unknown``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from erp_product_content_ai.domain.catalog import (
    Attribute,
    AttributeDef,
    AttributeKind,
    AttributeValue,
    CatalogRules,
    DataIssue,
)
from erp_product_content_ai.domain.catalog.issues import IssueCode, issue
from erp_product_content_ai.domain.catalog.measure import UnitError, to_canonical, unit_factor
from erp_product_content_ai.domain.shared import MessageParams

# Unit written in the ERP name itself, e.g. "Conteúdo líquido (ml)".
_LABEL_UNIT = re.compile(r"\(\s*([^\W\d_]+)\s*\)\s*$")


@dataclass(frozen=True)
class AttributeReading:
    """One ERP attribute already mapped and cleaned. A key may be read twice."""

    label: str  # ERP name as received, trimmed
    attribute: Attribute


def is_empty(value: AttributeValue | None) -> bool:
    return value is None or value is False or (isinstance(value, str) and not value.strip())


def clean_text(value: AttributeValue) -> str | None:
    """Text form of a value, or None when the value is not text (``True``)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return " ".join(str(value).split())


def label_unit(label: str, kind: AttributeKind) -> str | None:
    """Unit given in the ERP name, if it is a unit of the attribute's kind."""
    match = _LABEL_UNIT.search(label)
    if match and unit_factor(kind, match[1]) is not None:
        return match[1]
    return None


def map_attributes(
    raw: Mapping[str, AttributeValue | None], catalog: CatalogRules
) -> tuple[list[AttributeReading], list[DataIssue]]:
    readings: list[AttributeReading] = []
    issues: list[DataIssue] = []
    for name, value in raw.items():
        label = " ".join(name.split())
        if value is None or is_empty(value):
            continue
        key = catalog.key_for_label(label)
        if key is None:
            issues.append(
                issue(
                    IssueCode.UNKNOWN_ATTRIBUTE,
                    f"attribute {label!r} is not in the catalog; value ignored",
                    field=label,
                    params={"label": label},
                )
            )
            continue
        reading = _read(key, label, value, catalog.attributes[key])
        if isinstance(reading, DataIssue):
            issues.append(reading)
        else:
            readings.append(reading)
    return readings, issues


def _read(
    key: str, label: str, value: AttributeValue, definition: AttributeDef
) -> AttributeReading | DataIssue:
    if definition.kind == AttributeKind.TEXT:
        text = clean_text(value)
        if text is None:
            return issue(
                IssueCode.INVALID_VALUE,
                f"{label!r} = {value!r} is not a text value; value ignored",
                field=key,
                params={"label": label, "attribute": key},
            )
        return AttributeReading(label, Attribute(key=key, value=text))

    assert definition.unit is not None  # guaranteed by AttributeDef
    try:
        measure = to_canonical(
            value,
            definition.kind,
            definition.unit,
            default_unit=label_unit(label, definition.kind),
        )
    except UnitError as exc:
        return issue(
            IssueCode.UNIT_UNKNOWN,
            f"{label!r} = {value!r}: {exc}; value ignored",
            field=key,
            params=_unit_params(key, label, value, exc),
        )
    return AttributeReading(label, Attribute(key=key, value=measure.value, unit=measure.unit))


def _unit_params(key: str, label: str, value: AttributeValue, exc: UnitError) -> MessageParams:
    params: MessageParams = {"label": label, "attribute": key, "reason": exc.reason.value}
    if not isinstance(value, bool):  # a yes/no value has nothing to show
        params["value"] = value
    return params
