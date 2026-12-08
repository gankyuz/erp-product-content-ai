"""The synthetic catalog as the ERP would hand it over, without Odoo.

One ``RawProduct`` per variant, attributes by their ERP names: the shape the
extraction (T03) produces, so normalization and the demo queue can use the
seed without a running Odoo.
"""

from __future__ import annotations

from collections.abc import Iterator

from erp_product_content_ai.domain.catalog import RawProduct
from erp_product_content_ai.infrastructure.devtools.seed.models import SeedCatalog, SeedProduct


def raw_variants(product: SeedProduct, *, first_id: int = 0) -> Iterator[RawProduct]:
    t = product.template
    base = {
        line.attribute: line.values[0] for line in t.attribute_lines if not line.creates_variants
    }
    for i, variant in enumerate(t.variants):
        yield RawProduct(
            source_id=first_id + i,
            sku=variant.sku,
            name=t.name,
            category=t.category,
            price=t.list_price,
            attributes={**base, **variant.combination},
            existing_description=t.description_sale or None,
        )


def raw_products(catalog: SeedCatalog) -> list[RawProduct]:
    """Every variant of the catalog, with distinct ``source_id``."""
    out: list[RawProduct] = []
    for product in catalog.products:
        out.extend(raw_variants(product, first_id=len(out)))
    return out
