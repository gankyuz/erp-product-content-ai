from __future__ import annotations

from collections.abc import Callable

import pytest

from erp_product_content_ai.config import CatalogConfig, load_catalog
from erp_product_content_ai.domain import AttributeValue, RawProduct

MakeRaw = Callable[..., RawProduct]


@pytest.fixture(scope="session")
def catalog() -> CatalogConfig:
    """The real config/catalog.yaml: tests use its labels and categories, not the seed."""
    return load_catalog()


@pytest.fixture
def make_raw() -> MakeRaw:
    """Build a RawProduct as the extraction delivers it, with Odoo attribute names."""

    def build(
        category: str = "Casa e cozinha",
        attributes: dict[str, AttributeValue | None] | None = None,
        **fields: object,
    ) -> RawProduct:
        base: dict[str, object] = {
            "source_id": 1,
            "sku": "CAN-001",
            "name": "Caneca de cerâmica Aurora",
            "price": 49.9,
        }
        return RawProduct.model_validate(
            {**base, **fields, "category": category, "attributes": attributes or {}}
        )

    return build
