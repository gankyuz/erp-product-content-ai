from __future__ import annotations

import pytest

from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.infrastructure.config import load_catalog_rules


@pytest.fixture(scope="session")
def catalog() -> CatalogRules:
    """The real config/catalog.yaml: tests use its labels and categories, not the seed."""
    return load_catalog_rules()
