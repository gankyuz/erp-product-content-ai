"""The test-data builders themselves: valid defaults, immutability, early failure."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from tests.builders import a_product, a_raw_product

CATALOG = load_catalog_rules()


@pytest.mark.parametrize("category", [c.label for c in CATALOG.categories.values()])
def test_default_raw_product_of_every_category_is_ready_for_generation(category: str) -> None:
    result = normalize(a_raw_product().in_category(category).build(), CATALOG)
    assert result.ready_for_generation, result.issues
    assert result.issues == []


def test_raw_product_calls_do_not_change_the_original() -> None:
    base = a_raw_product()
    before = base.build()
    base.in_category("Moda").with_attribute("Voltagem", "220V").without("brand").priced_at(1)
    base.without_attributes().with_sku("X").named("Y").inactive().with_description("Z")
    assert base.build() == before


def test_raw_product_without_accepts_erp_name_or_catalog_key() -> None:
    supplement = a_raw_product().in_category("Suplementos alimentares")
    assert "GTIN" in supplement.build().attributes
    assert "GTIN" not in supplement.without("gtin").build().attributes
    assert "GTIN" not in supplement.without("GTIN").build().attributes


def test_raw_product_without_unknown_attribute_fails_on_build() -> None:
    builder = a_raw_product().without("voltage")
    with pytest.raises(ValueError, match=r"without\('voltage'\).*no attribute"):
        builder.build()


def test_raw_product_without_sku_fails_on_build() -> None:
    with pytest.raises(ValueError, match="needs a SKU"):
        a_raw_product().with_sku("  ").build()


def test_raw_product_attribute_needs_a_name() -> None:
    with pytest.raises(ValueError, match="needs an ERP attribute name"):
        a_raw_product().with_attribute("", "x")


def test_product_calls_do_not_change_the_original() -> None:
    base = a_product()
    before = base.build()
    base.in_category("infantil").priced_at(999).with_attribute("cor", "verde").without("material")
    base.with_blocking_issue("missing_attribute", field="brand").without_attributes()
    assert base.build() == before


def test_built_products_do_not_share_state() -> None:
    builder = a_product()
    first = builder.build()
    first.attributes[0].value = "vidro"
    assert builder.build().attributes[0].value == "cerâmica"


def test_product_with_attribute_replaces_the_same_key() -> None:
    product = a_product().with_attribute("cor", "verde").build()
    assert [a.value for a in product.attributes if a.key == "cor"] == ["verde"]


def test_product_without_unknown_attribute_fails_early() -> None:
    with pytest.raises(ValueError, match=r"without\('voltage'\).*has \['material'"):
        a_product().without("voltage")


def test_product_without_sku_or_name_fails_on_build() -> None:
    with pytest.raises(ValueError, match="needs a SKU"):
        a_product().with_sku("").build()
    with pytest.raises(ValueError, match="needs a name"):
        a_product().named(" ").build()
