"""Contradictory attributes: what is detected, what is not, and why.

Detected (``contradictory_attribute``, warning; the conflicting values are
discarded, never chosen, so the generator cannot cite the wrong one):

1. **Same attribute, different values.** Two ERP names map to the same key
   (``GTIN`` and ``EAN``; ``Cor`` and ``cor``) with values that differ after
   cleanup. Measures are compared after conversion, so ``"50mm"`` and
   ``"5 cm"`` agree; text is compared ignoring case and extra spaces.
2. **Net weight above weight** (``net_weight > weight``). Whether "Peso" is the
   gross weight or the product weight, it cannot be below the net content.
3. **Net volume above capacity** (``net_volume > capacity``).
   ASSUMPTION: when a product has both, ``capacity`` is the capacity of the
   package that holds the net content (no research source).

Not detected, on purpose:

- **Size against body measures** (e.g. size "P" with a 50 cm chest): the
  catalog has no body-measure attribute and the project has no researched size
  chart (R05 treats size charts as a channel artifact, R05-A7, A24). A size
  table written here would be invented.
- **Name against attributes** ("Caneca 350 ml" with capacity 500 ml, colour in
  the name): needs parsing free text; kits, multipacks and model names make it
  too ambiguous to flag reliably.
- **Implausible sizes** (a 2 m mug) and **attributes foreign to the category**
  (capacity on a T-shirt): the catalog has no ranges nor per-category allow-lists.

If an attribute dropped here is required, the completeness check reports it as
``missing_attribute`` BLOCKING (RN-01).
"""

from __future__ import annotations

from collections.abc import Sequence

from erp_product_content_ai.domain.catalog import Attribute, DataIssue
from erp_product_content_ai.domain.catalog.issues import IssueCode, issue
from erp_product_content_ai.domain.catalog.normalization.attributes import AttributeReading
from erp_product_content_ai.domain.shared import CASE

# (smaller, larger): the first may not exceed the second. Same kind and unit.
ORDERED_PAIRS: tuple[tuple[str, str], ...] = (
    ("net_weight", "weight"),
    ("net_volume", "capacity"),  # ASSUMPTION, see module docstring
)


def merge_readings(
    readings: Sequence[AttributeReading],
) -> tuple[list[Attribute], list[DataIssue]]:
    """One attribute per key; keys read with different values are dropped."""
    by_key: dict[str, list[AttributeReading]] = {}
    for reading in readings:
        by_key.setdefault(reading.attribute.key, []).append(reading)

    attributes: list[Attribute] = []
    issues: list[DataIssue] = []
    for key, group in by_key.items():
        if len({_comparable(r.attribute) for r in group}) == 1:
            attributes.append(group[0].attribute)
            continue
        seen = ", ".join(f"{r.label!r} = {r.attribute.as_text()!r}" for r in group)
        issues.append(
            issue(
                IssueCode.CONTRADICTORY_ATTRIBUTE,
                f"{key} has conflicting values ({seen}); values ignored",
                field=key,
                params={
                    CASE: "conflicting_values",
                    "attribute": key,
                    "values": "; ".join(f"{r.label}: {r.attribute.as_text()}" for r in group),
                },
            )
        )
    return attributes, issues


def check_ordered_measures(
    attributes: Sequence[Attribute],
) -> tuple[list[Attribute], list[DataIssue]]:
    """Drop both sides of every pair in ORDERED_PAIRS that is out of order."""
    by_key = {a.key: a for a in attributes}
    dropped: set[str] = set()
    issues: list[DataIssue] = []
    for small, large in ORDERED_PAIRS:
        a, b = by_key.get(small), by_key.get(large)
        if a is None or b is None or a.unit != b.unit:
            continue
        if _number(a) > _number(b):
            message = f"{small} ({a.as_text()}) is greater than {large} ({b.as_text()})"
            for key in (small, large):
                issues.append(
                    issue(
                        IssueCode.CONTRADICTORY_ATTRIBUTE,
                        f"{message}; {key} ignored",
                        field=key,
                        params={
                            CASE: "out_of_order",
                            "attribute": key,
                            "smaller": small,
                            "smaller_value": _number(a),
                            "larger": large,
                            "larger_value": _number(b),
                            "unit": a.unit or "",
                        },
                    )
                )
            dropped |= {small, large}
    return [a for a in attributes if a.key not in dropped], issues


def _comparable(attribute: Attribute) -> tuple[object, str | None]:
    value = attribute.value
    if isinstance(value, str):
        return " ".join(value.split()).casefold(), attribute.unit
    return value, attribute.unit


def _number(attribute: Attribute) -> float:
    value = attribute.value
    assert isinstance(value, int | float) and not isinstance(value, bool)
    return float(value)
