"""Stage 2 — normalize a RawProduct and detect data issues.  Task: T04.

Steps, each in its own module:

1. ``categories``: category key or label -> catalog key (``unknown_category``).
2. ``attributes``: ERP names -> catalog keys, value cleanup, measures to
   cm/g/ml (``unknown_attribute``, ``unit_unknown``, ``invalid_value``).
3. ``contradictions``: conflicting values (``contradictory_attribute``).
4. ``completeness``: required/recommended per category (``missing_attribute``,
   BLOCKING for required: RN-01).
"""

from __future__ import annotations

from erp_product_content_ai.domain import NormalizedProduct, RawProduct
from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.normalization.attributes import map_attributes
from erp_product_content_ai.normalization.categories import resolve_category
from erp_product_content_ai.normalization.completeness import check_completeness
from erp_product_content_ai.normalization.contradictions import (
    check_ordered_measures,
    merge_readings,
)


def normalize(product: RawProduct, catalog: CatalogRules) -> NormalizedProduct:
    """Clean a RawProduct against the catalog. Pure: no I/O, input untouched."""
    category, category_issue = resolve_category(product.category, catalog)
    readings, issues = map_attributes(product.attributes, catalog)
    attributes, merge_issues = merge_readings(readings)
    attributes, order_issues = check_ordered_measures(attributes)
    issues = [
        *([category_issue] if category_issue else []),
        *issues,
        *merge_issues,
        *order_issues,
    ]
    issues += check_completeness(attributes, category, catalog, issues)
    return NormalizedProduct(
        source_id=product.source_id,
        sku=product.sku.strip(),
        name=" ".join(product.name.split()),
        category=category,
        price=product.price,
        attributes=attributes,
        issues=issues,
    )
