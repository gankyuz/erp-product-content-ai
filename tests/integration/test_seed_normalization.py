"""Seed (T02) x normalization (T04): every planted dirt is caught, clean data is not flagged.

Both tasks were built in parallel against config/catalog.yaml. This test checks
the contract end to end, on the food catalog (default since T18) and on the
multi-category one. Thin records (``thin_data``, T18) are expected to get one
``missing_attribute`` warning per recommended attribute left out, and nothing else.
`raw_variants` is a minimal stand-in for extraction (T03):
one RawProduct per Odoo variant, attributes by their ERP names.
"""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.catalog import CatalogRules, IssueSeverity, Product
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.devtools.seed import generate_catalog, raw_variants
from erp_product_content_ai.infrastructure.devtools.seed.models import DirtKind, SeedProduct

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


@pytest.fixture(scope="module", params=["alimentos", "multicategoria"])
def normalized(request: pytest.FixtureRequest) -> list[tuple[SeedProduct, Product]]:
    catalog: CatalogRules = load_catalog_rules()
    seed = generate_catalog(catalog, profile=request.param)
    return [(p, normalize(raw, catalog)) for p in seed.products for raw in raw_variants(p)]


def _codes(n: Product) -> set[tuple[str, str | None]]:
    return {(i.code, i.field) for i in n.issues}


def test_rn01_missing_required_attribute_blocks(
    normalized: list[tuple[SeedProduct, Product]],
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
    normalized: list[tuple[SeedProduct, Product]],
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
    normalized: list[tuple[SeedProduct, Product]],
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


def _thin(p: SeedProduct) -> set[tuple[str, str | None]]:
    """The warnings a thin record is expected to get: one per attribute left out."""
    return {
        ("missing_attribute", key)
        for d in p.dirt
        if d.kind == DirtKind.THIN_DATA
        for key in d.missing
    }


def test_clean_products_have_no_attribute_issues(
    normalized: list[tuple[SeedProduct, Product]],
) -> None:
    flagged = [
        (p.sku, sorted(c for c in _codes(n) - _thin(p) if c[0] in FLAGS))
        for p, n in normalized
        if not any(p.has(k) for k in ATTRIBUTE_DIRT)
        and (any(code in FLAGS for code, _ in _codes(n) - _thin(p)) or not n.ready_for_generation)
    ]
    assert flagged == []


def test_thin_records_are_warned_about_each_attribute_left_out(
    normalized: list[tuple[SeedProduct, Product]],
) -> None:
    misses = [
        (p.sku, sorted(_thin(p) - _codes(n)))
        for p, n in normalized
        if p.has(DirtKind.THIN_DATA) and not _thin(p) <= _codes(n)
    ]
    assert misses == []
    warned = [
        i for p, n in normalized for i in n.issues if ("missing_attribute", i.field) in _thin(p)
    ]
    assert warned and all(i.severity == IssueSeverity.WARNING for i in warned)


def test_every_dirt_kind_is_exercised(
    normalized: list[tuple[SeedProduct, Product]],
) -> None:
    planted = {d.kind for p, _ in normalized for d in p.dirt}
    assert planted == set(DirtKind)
