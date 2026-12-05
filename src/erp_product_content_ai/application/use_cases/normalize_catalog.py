"""Read products from the ERP and normalize them (stages 1–2, RN-01)."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import islice

from erp_product_content_ai.application.ports import ProductSource
from erp_product_content_ai.application.queries import ProductQuery
from erp_product_content_ai.domain.catalog import CatalogRules, Product
from erp_product_content_ai.domain.catalog.normalization import normalize


@dataclass(frozen=True)
class NormalizeCatalog:
    products: ProductSource
    catalog_rules: CatalogRules

    def execute(self, query: ProductQuery) -> list[Product]:
        """Normalized products in source order; ``ready_for_generation`` tells RN-01 apart."""
        raw = islice(self.products.fetch(query), query.max_products)
        return [normalize(product, self.catalog_rules) for product in raw]
