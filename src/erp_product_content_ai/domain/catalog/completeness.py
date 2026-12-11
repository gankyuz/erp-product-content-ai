"""How complete a product's record is (ADR 0011, A.4): filled ÷ expected attributes.

Expected = the required and recommended attributes of the product's category
and, when its ``product_type`` is one the category lists, of that type
(config/catalog.yaml). A product of an unknown category is expected to have
only ``default_required``. Shown in the review queue as a sign of a thin record;
it never blocks generation (RN-01 stays with the required attributes).
"""

from __future__ import annotations

from dataclasses import dataclass

from erp_product_content_ai.domain.catalog.product import Product
from erp_product_content_ai.domain.catalog.rules import PRODUCT_TYPE, CatalogRules

# ASSUMPTION: below 60% of the expected attributes the record is shown as thin
# (project choice, no research source; R06 has no threshold for it).
LOW_COMPLETENESS = 0.6


@dataclass(frozen=True)
class Completeness:
    """Value object: which expected attributes a product has and which it lacks."""

    expected: tuple[str, ...]
    filled: tuple[str, ...]

    @property
    def missing(self) -> tuple[str, ...]:
        return tuple(k for k in self.expected if k not in self.filled)

    @property
    def ratio(self) -> float:
        return len(self.filled) / len(self.expected) if self.expected else 1.0

    @property
    def is_low(self) -> bool:
        return self.ratio < LOW_COMPLETENESS


def product_type_of(product: Product, catalog: CatalogRules) -> str | None:
    """The type key of the product's ``product_type`` value; None if absent or unknown."""
    attribute = product.attribute(PRODUCT_TYPE)
    if attribute is None:
        return None
    return catalog.product_type_key(product.category, str(attribute.value))


def completeness(product: Product, catalog: CatalogRules) -> Completeness:
    """Filled ÷ expected attributes for the product's category and type."""
    if product.category in catalog.categories:
        expected = catalog.expected_for(product.category, product_type_of(product, catalog))
    else:
        expected = list(catalog.default_required)
    present = {a.key for a in product.attributes}
    return Completeness(expected=tuple(expected), filled=tuple(k for k in expected if k in present))
