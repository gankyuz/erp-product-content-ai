"""NormalizeCatalog: products from the source, normalized against the catalog (RN-01)."""

from __future__ import annotations

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.application.use_cases import NormalizeCatalog
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from tests.builders import a_raw_product
from tests.fakes import InMemoryProductSource


def test_rn01_products_without_required_attributes_are_not_ready() -> None:
    source = InMemoryProductSource(
        [
            a_raw_product().with_sku("OK-1").build(),
            a_raw_product().with_sku("NO-BRAND").without("brand").build(),
        ]
    )
    products = NormalizeCatalog(source, load_catalog_rules()).execute(ProductQuery.all())
    assert [(p.sku, p.ready_for_generation) for p in products] == [
        ("OK-1", True),
        ("NO-BRAND", False),
    ]


def test_query_reaches_the_source_and_limit_is_respected() -> None:
    source = InMemoryProductSource(
        [a_raw_product().with_sku(f"SKU-{i}").build() for i in range(5)]
        + [a_raw_product().with_sku("OFF").inactive().build()]
    )
    query = ProductQuery.all().active().limit(2)
    products = NormalizeCatalog(source, load_catalog_rules()).execute(query)
    assert [p.sku for p in products] == ["SKU-0", "SKU-1"]
    assert source.queries == [query]
