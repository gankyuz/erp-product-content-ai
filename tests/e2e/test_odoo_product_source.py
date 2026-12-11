"""Extraction (T03) x seed (T02) x normalization (T04), against the real development Odoo.

The same criterion as tests/integration/test_seed_normalization.py, now with the
products read from the ERP by `OdooProductSource` instead of built from the seed
in memory: every SKU of data/seed_manifest.json comes back, every planted dirt is
caught and no clean product is flagged. Read only: nothing is written.

Run with `uv run pytest -m odoo` after `erp-content seed`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.bootstrap import AppBuilder, MissingSettingError
from erp_product_content_ai.domain.catalog import IssueSeverity, Product, RawProduct
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.infrastructure.odoo import OdooProductSource

pytestmark = pytest.mark.odoo

MANIFEST = Path("data/seed_manifest.json")
ATTRIBUTE_DIRT = {"missing_required_attribute", "contradictory_attributes", "ambiguous_unit"}
FLAGS = {
    "unknown_attribute",
    "unit_unknown",
    "unknown_category",
    "invalid_value",
    "missing_attribute",
    "contradictory_attribute",
}

Item = dict[str, Any]


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    if MANIFEST.exists():
        data: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
        return data
    pytest.importorskip("faker")
    from erp_product_content_ai.infrastructure.devtools.seed import build_manifest

    tools = AppBuilder.from_env().build_devtools()
    return build_manifest(tools.catalog_seeder().generate(), tools.rules.catalog)


@pytest.fixture(scope="module")
def source() -> OdooProductSource:
    builder = AppBuilder.from_env()
    try:
        source = OdooProductSource.from_settings(builder.settings)
    except MissingSettingError as exc:
        pytest.skip(str(exc))
    builder.build_devtools().ensure_local_odoo(source.conn.url)
    return source


@pytest.fixture(scope="module")
def extracted(source: OdooProductSource) -> list[RawProduct]:
    start = time.perf_counter()
    products = list(source.fetch(ProductQuery.all()))
    elapsed = time.perf_counter() - start
    print(f"\nOdooProductSource.fetch(all): {len(products)} SKUs in {elapsed:.2f}s")
    return products


@pytest.fixture(scope="module")
def normalized(
    manifest: dict[str, Any], extracted: list[RawProduct]
) -> list[tuple[str, Item, RawProduct, Product]]:
    """(variant SKU, manifest item, raw, normalized) for every extracted seed SKU."""
    by_variant = {sku: item for item in manifest["items"].values() for sku in item["variant_skus"]}
    catalog = AppBuilder.from_env().rules.catalog
    return [
        (raw.sku, by_variant[raw.sku], raw, normalize(raw, catalog))
        for raw in extracted
        if raw.sku in by_variant
    ]


def _dirt(item: Item, kind: str) -> list[Item]:
    return [d for d in item["dirt"] if d["kind"] == kind]


def _codes(product: Product) -> set[tuple[str, str | None]]:
    return {(i.code, i.field) for i in product.issues}


def test_fetch_all_returns_every_seed_sku_once(
    manifest: dict[str, Any], extracted: list[RawProduct]
) -> None:
    expected = sorted(sku for item in manifest["items"].values() for sku in item["variant_skus"])
    skus = [p.sku for p in extracted]
    # The food catalog of T18: 120 products of café, mel and chocolate, no variants.
    assert (manifest["profile"], manifest["products"]) == ("alimentos", 120)
    assert len(expected) == manifest["variants"] == 120
    assert sorted(skus) == expected  # nothing missing, nothing repeated, nothing extra


def test_every_variant_carries_its_template_data(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    wrong = [
        sku
        for sku, item, raw, product in normalized
        if raw.name != item["name"]
        or product.category != item["category"]
        or raw.price <= 0
        or not raw.active
    ]
    assert wrong == []


def test_missing_description_products_have_none(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    described = [
        sku
        for sku, item, raw, _ in normalized
        if _dirt(item, "missing_description") and raw.existing_description is not None
    ]
    assert described == []


def test_rn01_missing_required_attribute_blocks(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    misses = [
        (sku, d["attribute"])
        for sku, item, _, product in normalized
        for d in _dirt(item, "missing_required_attribute")
        if d["attribute"]
        not in {i.field for i in product.issues if i.severity == IssueSeverity.BLOCKING}
    ]
    assert misses == []


def test_every_contradiction_is_detected(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    misses = [
        (sku, d.get("subtype"))
        for sku, item, _, product in normalized
        for d in _dirt(item, "contradictory_attributes")
        if not any(code == "contradictory_attribute" for code, _ in _codes(product))
    ]
    assert misses == []


def test_ambiguous_units_are_refused_and_mixed_units_converted(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    misses = []
    for sku, item, _, product in normalized:
        for d in item["dirt"]:
            attribute = d.get("attribute") or ""
            unknown = ("unit_unknown", attribute) in _codes(product)
            if d["kind"] == "ambiguous_unit" and not unknown:
                misses.append((sku, attribute, "ambiguous accepted"))
            if d["kind"] == "mixed_units" and (unknown or product.attribute(attribute) is None):
                misses.append((sku, attribute, "mixed unit not converted"))
    assert misses == []


def _thin(item: Item) -> set[tuple[str, str | None]]:
    """The warnings a thin record (T18) gets: one per recommended attribute left out."""
    return {("missing_attribute", key) for d in _dirt(item, "thin_data") for key in d["missing"]}


def test_clean_products_have_no_attribute_issues(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    flagged = [
        (sku, sorted(c for c in _codes(product) - _thin(item) if c[0] in FLAGS))
        for sku, item, _, product in normalized
        if not any(d["kind"] in ATTRIBUTE_DIRT for d in item["dirt"])
        and (
            any(code in FLAGS for code, _ in _codes(product) - _thin(item))
            or not product.ready_for_generation
        )
    ]
    assert flagged == []


def test_thin_records_read_from_odoo_are_warned_about_what_they_lack(
    normalized: list[tuple[str, Item, RawProduct, Product]],
) -> None:
    thin = [(sku, item, product) for sku, item, _, product in normalized if item["thin_data"]]
    assert thin
    assert [sku for sku, item, product in thin if not _thin(item) <= _codes(product)] == []


def test_every_dirt_kind_reaches_the_check(
    manifest: dict[str, Any], normalized: list[tuple[str, Item, RawProduct, Product]]
) -> None:
    planted = {d["kind"] for _, item, _, _ in normalized for d in item["dirt"]}
    assert planted == set(manifest["dirt"])


def test_query_filters_reach_odoo(source: OdooProductSource, manifest: dict[str, Any]) -> None:
    food = {
        sku
        for item in manifest["items"].values()
        if item["category"] == "alimentos"
        for sku in item["variant_skus"]
    }
    by_key = [p.sku for p in source.fetch(ProductQuery.all().active().in_categories("alimentos"))]
    by_label = [p.sku for p in source.fetch(ProductQuery.all().in_categories("Alimentos"))]
    assert sorted(by_key) == sorted(by_label) == sorted(food)
    assert list(source.fetch(ProductQuery.all().in_categories("Outros alimentos"))) == []

    limited = list(source.fetch(ProductQuery.all().only_missing_description().limit(5)))
    assert len(limited) == 5
    assert all(p.existing_description is None for p in limited)
    assert list(source.fetch(ProductQuery.all().in_categories("Categoria inexistente"))) == []
