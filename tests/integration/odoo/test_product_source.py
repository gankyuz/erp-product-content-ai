"""OdooProductSource (T03) on answers recorded from the real Odoo 18 (tests/fixtures/odoo).

Each fixture is one ProductQuery run against the development Odoo with the seed
of T02 (see cassette.py); the expected values below are the products of
data/seed_manifest.json as Odoo stores them. No Odoo is needed.
"""

from __future__ import annotations

from typing import Any

import pytest

from erp_product_content_ai.domain.catalog import IssueSeverity, RawProduct
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.odoo import OdooConnection, OdooProductSource
from tests.integration.odoo.cassette import SCENARIOS, Cassette

CONN = OdooConnection(url="http://localhost:8069", db="catalogo", user="admin", password="admin")
READS = {"search", "search_read", "search_count", "read", "fields_get"}


def _fetch(name: str) -> tuple[list[RawProduct], Cassette]:
    scenario = SCENARIOS[name]
    cassette = Cassette(name)
    source = OdooProductSource(
        CONN, load_catalog_rules(), batch_size=scenario.batch_size, proxy_factory=cassette.proxy
    )
    return list(source.fetch(scenario.query)), cassette


def _product_searches(cassette: Cassette) -> list[tuple[Any, Any]]:
    return [
        (args[0], kwargs)
        for model, method, args, kwargs in cassette.calls
        if (model, method) == ("product.product", "search_read")
    ]


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_only_reads_and_replays_every_recorded_call(name: str) -> None:
    _, cassette = _fetch(name)
    assert {method for _, method, _, _ in cassette.calls} <= READS
    assert len(cassette.calls) == len(cassette.recorded)


def test_maps_a_single_variant_product() -> None:
    products, _ = _fetch("first_products")
    mug = products[0]
    assert mug == RawProduct(
        source_id=2,  # the product.product id, not the template's
        sku="COZ-0001",
        name="Caneca de ágata 350 ml Utilità Casa",  # template name, without "[COZ-0001]"
        category="Casa e cozinha",
        price=47.9,
        active=True,
        attributes={
            "Marca": "Utilità Casa",
            "Modelo": "UC-714",
            "GTIN": "7899709400944",
            "Material": "Ágata",
            "Cor": "Branco",  # a variant attribute with one value: read from the combination
            "Capacidade": "350 ml",
        },
        existing_description=None,  # description_ecommerce is False in Odoo
        image_urls=[],
    )


def test_one_product_per_variant_in_id_order() -> None:
    products, cassette = _fetch("first_products")
    variants = cassette.rows("product.product", "search_read")
    assert [p.source_id for p in products] == [v["id"] for v in variants]
    assert [p.sku for p in products] == [f"COZ-000{i}" for i in range(1, 7)]
    assert [p.price for p in products] == [v["lst_price"] for v in variants]


def test_attributes_keep_the_odoo_names_and_raw_values() -> None:
    by_sku = {p.sku: p for p in _fetch("first_products")[0]}
    assert "Código de barras" in by_sku["COZ-0002"].attributes  # alternative label, as written
    assert by_sku["COZ-0003"].attributes["Peso"] == "3.400 g"  # no cleanup here
    assert by_sku["COZ-0005"].attributes["Comprimento"] == "0,3m"


def test_fashion_variants_get_their_colour_and_size_and_the_template_attributes() -> None:
    products, _ = _fetch("fashion_in_batches")
    assert len(products) == 8
    assert {p.name for p in products} == {"Vestido midi de linho Algodoaria"}
    assert [(p.sku, p.attributes["Cor"], p.attributes["Tamanho"]) for p in products[:2]] == [
        ("MOD-0001-TER-P", "Terracota", "P"),
        ("MOD-0001-TER-M", "Terracota", "M"),
    ]
    assert products[-1].sku == "MOD-0001-VERO-GG"
    assert products[-1].attributes["Cor"] == "Verde-oliva"
    for p in products:
        assert p.category == "Moda"
        assert p.attributes["Marca"] == "Algodoaria"
        assert p.attributes["Gênero"] == "Feminino"
        assert p.attributes["Composição"] == "100% linho"


def test_reads_in_batches_and_reads_each_template_once() -> None:
    _, cassette = _fetch("fashion_in_batches")
    searches = _product_searches(cassette)
    assert [(kw["offset"], kw["limit"]) for _, kw in searches] == [(0, 3), (3, 3), (6, 2)]
    template_reads = [c for c in cassette.calls if c[:2] == ("product.template", "read")]
    assert len(template_reads) == 1  # the 8 variants share one template


def test_active_and_category_key_become_the_odoo_domain() -> None:
    _, cassette = _fetch("fashion_in_batches")
    moda = next(
        r["id"]
        for r in cassette.rows("product.category", "search_read")
        if r["complete_name"] == "Moda"
    )
    domain, kwargs = _product_searches(cassette)[0]
    assert domain == [
        ["sale_ok", "=", True],
        ["active", "=", True],
        ["categ_id", "child_of", [moda]],
    ]
    assert kwargs["context"] == {}  # archived records stay out


def test_all_reads_archived_variants_too() -> None:
    _, cassette = _fetch("first_products")
    domain, kwargs = _product_searches(cassette)[0]
    assert domain == [["sale_ok", "=", True]]
    assert kwargs["context"] == {"active_test": False}
    assert kwargs["limit"] == 6


def test_missing_description_and_category_label_become_the_odoo_domain() -> None:
    products, cassette = _fetch("missing_description_by_label")
    cosmetics = next(
        r["id"]
        for r in cassette.rows("product.category", "search_read")
        if r["complete_name"] == "Cosméticos"
    )
    domain, _ = _product_searches(cassette)[0]
    assert ["description_ecommerce", "=", False] in domain
    assert ["categ_id", "child_of", [cosmetics]] in domain
    assert [p.sku for p in products] == ["COS-0001", "COS-0002", "COS-0003", "COS-0004"]
    assert all(p.existing_description is None and p.category == "Cosméticos" for p in products)


def test_unknown_category_reads_no_product() -> None:
    products, cassette = _fetch("unknown_category")
    assert products == []
    assert [c[:2] for c in cassette.calls] == [("product.category", "search_read")]


def test_absent_attribute_is_left_out_not_invented() -> None:
    cos = {p.sku: p for p in _fetch("missing_description_by_label")[0]}
    assert "Marca" not in cos["COS-0001"].attributes  # no brand line in Odoo


def test_planted_dirt_reaches_normalization() -> None:
    """The dirt of data/seed_manifest.json for COZ-0001..0006, read from the real ERP."""
    catalog = load_catalog_rules()
    n = {p.sku: normalize(p, catalog) for p in _fetch("first_products")[0]}
    assert n["COZ-0001"].ready_for_generation and n["COZ-0001"].issues == []
    # missing_required_attribute: Modelo left out
    assert ("missing_attribute", "model", IssueSeverity.BLOCKING) in {
        (i.code, i.field, i.severity) for i in n["COZ-0002"].issues
    }
    # ambiguous_unit: "3.400 g"
    assert ("unit_unknown", "weight") in {(i.code, i.field) for i in n["COZ-0003"].issues}
    # mixed_units: "400 mm" and "0,3m" converted to cm
    length = n["COZ-0004"].attribute("length")
    assert length is not None and (length.value, length.unit) == (40, "cm")
    length = n["COZ-0005"].attribute("length")
    assert length is not None and (length.value, length.unit) == (30, "cm")
