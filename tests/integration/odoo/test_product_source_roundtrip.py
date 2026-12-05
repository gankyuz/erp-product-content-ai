"""OdooProductSource (T03) against the fake Odoo of conftest.py, over the XML-RPC wire.

The catalog writer puts templates in the fake; the source reads them back. These
cover what the seed does not have in the real Odoo: several values in a line that
creates no variant, variant price extras, HTML descriptions, archived variants,
subcategories, products that are not sold and variants without a SKU.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import pytest

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.domain.catalog import RawProduct
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.odoo import (
    AttributeLine,
    OdooConnection,
    OdooProductSource,
    TemplateSpec,
    VariantSpec,
    write_catalog,
)
from erp_product_content_ai.infrastructure.settings import Settings

if TYPE_CHECKING:  # the fake lives in tests/integration/odoo/conftest.py (fixture `odoo`)
    from conftest import FakeOdoo

LOCAL = OdooConnection(url="http://localhost:8069", db="catalogo", user="admin", password="admin")

MUG = TemplateSpec(
    name="Caneca de cerâmica 350 ml Casa Aurora",
    category="Casa e cozinha",
    list_price=49.9,
    description_sale="Texto que vai para pedidos e faturas.",
    attribute_lines=(
        AttributeLine(attribute="Marca", values=("Casa Aurora",)),
        AttributeLine(attribute="Modelo", values=("CA-1",)),
        AttributeLine(attribute="Material", values=("Cerâmica", "Esmalte")),  # no variant
        AttributeLine(attribute="Capacidade", values=("350 ml",)),
    ),
    variants=(VariantSpec(sku="COZ-9001"),),
)
SHIRT = TemplateSpec(
    name="Camiseta básica Trama Urbana",
    category="Moda",
    list_price=59.9,
    attribute_lines=(
        AttributeLine(attribute="Marca", values=("Trama Urbana",)),
        AttributeLine(attribute="Gênero", values=("Masculino",)),
        AttributeLine(attribute="Cor", values=("Branco", "Preto"), creates_variants=True),
        AttributeLine(attribute="Tamanho", values=("P", "M"), creates_variants=True),
    ),
    variants=tuple(
        VariantSpec(sku=f"MOD-9001-{c[:3].upper()}-{s}", combination={"Cor": c, "Tamanho": s})
        for c in ("Branco", "Preto")
        for s in ("P", "M")
    ),
)


@pytest.fixture
def source(odoo: FakeOdoo) -> OdooProductSource:
    write_catalog(LOCAL, [MUG, SHIRT], proxy_factory=odoo.proxy)
    return OdooProductSource(LOCAL, load_catalog_rules(), proxy_factory=odoo.proxy)


def _fetch(source: OdooProductSource, query: ProductQuery) -> dict[str, RawProduct]:
    return {p.sku: p for p in source.fetch(query)}


def _template(odoo: FakeOdoo, sku: str) -> dict[str, object]:
    return odoo.template_of(sku)


def test_one_raw_product_per_variant_with_its_combination(source: OdooProductSource) -> None:
    products = _fetch(source, ProductQuery.all())
    assert sorted(products) == sorted(["COZ-9001", *SHIRT.skus])
    shirt = products["MOD-9001-PRE-M"]
    assert shirt.attributes == {
        "Marca": "Trama Urbana",
        "Gênero": "Masculino",
        "Cor": "Preto",
        "Tamanho": "M",
    }
    assert (shirt.name, shirt.category, shirt.price) == (SHIRT.name, "Moda", 59.9)


def test_several_values_in_a_line_without_variants_are_kept_joined(
    source: OdooProductSource,
) -> None:
    mug = _fetch(source, ProductQuery.all())["COZ-9001"]
    assert mug.attributes["Material"] == "Cerâmica, Esmalte"
    material = normalize(mug, load_catalog_rules()).attribute("material")
    assert material is not None and material.value == "Cerâmica, Esmalte"


def test_variant_price_includes_the_price_extra(odoo: FakeOdoo, source: OdooProductSource) -> None:
    black = next(
        ptav
        for ptav in odoo.rows("product.template.attribute.value")
        if odoo.tables["product.attribute.value"][ptav["product_attribute_value_id"]]["name"]
        == "Preto"
    )
    black["price_extra"] = 10.0
    products = _fetch(source, ProductQuery.all())
    assert products["MOD-9001-PRE-P"].price == pytest.approx(69.9)
    assert products["MOD-9001-BRA-P"].price == pytest.approx(59.9)


def test_description_comes_from_the_ecommerce_field_as_text(
    odoo: FakeOdoo, source: OdooProductSource
) -> None:
    mug = _fetch(source, ProductQuery.all())["COZ-9001"]
    assert mug.existing_description is None  # description_sale is not read (RN-07, ADR 0004)

    _template(odoo, "COZ-9001")["description_ecommerce"] = (
        "<p>Caneca <b>resistente</b> &amp; leve.</p><p>Vai ao micro-ondas.</p>"
    )
    _template(odoo, "MOD-9001-BRA-P")["description_ecommerce"] = '<p style="x"><br></p>'
    products = _fetch(source, ProductQuery.all())
    assert products["COZ-9001"].existing_description == (
        "Caneca resistente & leve.\nVai ao micro-ondas."
    )
    assert products["MOD-9001-BRA-P"].existing_description is None


def test_only_missing_description(odoo: FakeOdoo, source: OdooProductSource) -> None:
    _template(odoo, "COZ-9001")["description_ecommerce"] = "<p>Já publicado.</p>"
    products = _fetch(source, ProductQuery.all().only_missing_description())
    assert sorted(products) == sorted(SHIRT.skus)


def test_archived_variants_come_only_without_active(
    odoo: FakeOdoo, source: OdooProductSource
) -> None:
    variant = next(r for r in odoo.rows("product.product") if r["default_code"] == "MOD-9001-BRA-P")
    variant["active"] = False
    every = _fetch(source, ProductQuery.all())
    assert every["MOD-9001-BRA-P"].active is False
    assert "MOD-9001-BRA-P" not in _fetch(source, ProductQuery.all().active())


def test_categories_by_key_label_or_path_include_subcategories(
    odoo: FakeOdoo, source: OdooProductSource
) -> None:
    moda = next(i for i, r in odoo.tables["product.category"].items() if r["name"] == "Moda")
    kids = odoo.tables["product.category"]
    kids[999] = {"name": "Infantil", "parent_id": moda}
    _template(odoo, "COZ-9001")["categ_id"] = 999

    by_key = _fetch(source, ProductQuery.all().in_categories("moda"))
    assert sorted(by_key) == sorted(["COZ-9001", *SHIRT.skus])
    assert by_key["COZ-9001"].category == "Moda / Infantil"
    assert sorted(_fetch(source, ProductQuery.all().in_categories(" moda / infantil "))) == [
        "COZ-9001"
    ]
    assert _fetch(source, ProductQuery.all().in_categories("cozinha")) == {}


def test_products_not_for_sale_are_left_out(odoo: FakeOdoo, source: OdooProductSource) -> None:
    _template(odoo, "COZ-9001")["sale_ok"] = False  # like Odoo's own delivery product
    assert "COZ-9001" not in _fetch(source, ProductQuery.all())


def test_limit_counts_variants_across_batches(odoo: FakeOdoo) -> None:
    write_catalog(LOCAL, [MUG, SHIRT], proxy_factory=odoo.proxy)
    source = OdooProductSource(LOCAL, load_catalog_rules(), batch_size=2, proxy_factory=odoo.proxy)
    odoo.calls.clear()
    products = list(source.fetch(ProductQuery.all().limit(3)))
    assert [p.sku for p in products] == ["COZ-9001", *SHIRT.skus[:2]]
    assert odoo.calls.count(("product.product", "search_read")) == 2


def test_variant_without_sku_is_skipped_with_a_warning(
    odoo: FakeOdoo, source: OdooProductSource, caplog: pytest.LogCaptureFixture
) -> None:
    variant = next(r for r in odoo.rows("product.product") if r["default_code"] == "MOD-9001-BRA-M")
    variant["default_code"] = False
    with caplog.at_level(logging.WARNING):
        products = _fetch(source, ProductQuery.all())
    assert "MOD-9001-BRA-M" not in products and len(products) == 4
    assert "has no SKU" in caplog.text


def test_never_writes(odoo: FakeOdoo, source: OdooProductSource) -> None:
    odoo.calls.clear()
    list(source.fetch(ProductQuery.all().active().only_missing_description().in_categories("moda")))
    assert {method for _, method in odoo.calls} <= {"search_read", "read"}


def test_from_settings_reads_the_connection_and_the_catalog() -> None:
    settings = Settings(
        odoo_url="http://localhost:8069", odoo_db="catalogo", odoo_user="u", odoo_password="p"
    )
    source = OdooProductSource.from_settings(settings)
    assert source.conn == OdooConnection("http://localhost:8069", "catalogo", "u", "p")
    assert "moda" in source.catalog.categories


def test_batch_size_must_be_positive() -> None:
    with pytest.raises(ValueError, match="batch_size must be at least 1"):
        OdooProductSource(LOCAL, load_catalog_rules(), batch_size=0)
