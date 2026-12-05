from __future__ import annotations

import pytest

from erp_product_content_ai.config import CatalogConfig, load_catalog


@pytest.fixture(scope="session")
def catalog() -> CatalogConfig:
    """The real config/catalog.yaml: tests use its labels and categories, not the seed."""
    return load_catalog()
