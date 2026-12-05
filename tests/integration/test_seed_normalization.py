"""Seed (T02) x normalization (T04): every planted dirt is caught, clean data is not flagged.

Both tasks were built in parallel against config/catalog.yaml. This test checks
the contract end to end. `_to_raw` is a minimal stand-in for extraction (T03):
one RawProduct per Odoo variant, attributes by their ERP names.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from erp_product_content_ai.domain import IssueSeverity, NormalizedProduct, RawProduct
from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.normalization import normalize
from erp_product_content_ai.seed import generate_catalog
from erp_product_content_ai.seed.models import DirtKind, SeedProduct

ATTRIBUTE_DIRT = {
    DirtKind.MISSING_REQUIRED_ATTRIBUTE,
    DirtKind.CONTRADICTORY_ATTRIBUTES,
    DirtKind.AMBIGUOUS_UNIT,
}
FLAGS = {
    "unknown_attribute",
    "unit_unknown",
    "unknown_category",
    "invalid_value",
    "missing_attribute",
    "contradictory_attribute",
}


def _to_raw(product: SeedProduct) -> Iterator[RawProduct]:
    t = product.template
    base = {
        line.attribute: line.values[0] for line in t.attribute_lines if not line.creates_variants
    }
    for i, variant in enumerate(t.variants):
        yield RawProduct(
            source_id=i,
            sku=variant.sku,
            name=t.name,
            category=t.category,
            price=t.list_price,
            attributes={**base, **variant.combination},
            existing_description=t.description_sale or None,
        )


@pytest.fixture(scope="module")
def normalized() -> list[tuple[SeedProduct, NormalizedProduct]]:
    catalog: CatalogRules = load_catalog_rules()
    seed = generate_catalog(catalog, products=300)
    return [(p, normalize(raw, catalog)) for p in seed.products for raw in _to_raw(p)]


def _codes(n: NormalizedProduct) -> set[tuple[str, str | None]]:
    return {(i.code, i.field) for i in n.issues}


def test_rn01_missing_required_attribute_blocks(
    normalized: list[tuple[SeedProduct, NormalizedProduct]],
) -> None:
    misses = [
        (p.sku, d.attribute)
        for p, n in normalized
        for d in p.dirt
        if d.kind == DirtKind.MISSING_REQUIRED_ATTRIBUTE
        and d.attribute not in {i.field for i in n.issues if i.severity == IssueSeverity.BLOCKING}
    ]
    assert misses == []


def test_every_contradiction_is_detected(
    normalized: list[tuple[SeedProduct, NormalizedProduct]],
) -> None:
    misses = [
        (p.sku, d.subtype)
        for p, n in normalized
        for d in p.dirt
        if d.kind == DirtKind.CONTRADICTORY_ATTRIBUTES
        and not any(code == "contradictory_attribute" for code, _ in _codes(n))
    ]
    assert misses == []


def test_ambiguous_units_are_refused_and_mixed_units_converted(
    normalized: list[tuple[SeedProduct, NormalizedProduct]],
) -> None:
    misses = []
    for p, n in normalized:
        for d in p.dirt:
            unknown = ("unit_unknown", d.attribute) in _codes(n)
            if d.kind == DirtKind.AMBIGUOUS_UNIT and not unknown:
                misses.append((p.sku, d.attribute, "ambiguous accepted"))
            if d.kind == DirtKind.MIXED_UNITS and (
                unknown or n.attribute(d.attribute or "") is None
            ):
                misses.append((p.sku, d.attribute, "mixed unit not converted"))
    assert misses == []


def test_clean_products_have_no_attribute_issues(
    normalized: list[tuple[SeedProduct, NormalizedProduct]],
) -> None:
    flagged = [
        (p.sku, sorted(c for c in _codes(n) if c[0] in FLAGS))
        for p, n in normalized
        if not any(p.has(k) for k in ATTRIBUTE_DIRT)
        and (any(code in FLAGS for code, _ in _codes(n)) or not n.ready_for_generation)
    ]
    assert flagged == []


def test_every_dirt_kind_is_exercised(
    normalized: list[tuple[SeedProduct, NormalizedProduct]],
) -> None:
    planted = {d.kind for p, _ in normalized for d in p.dirt}
    assert planted == set(DirtKind)
