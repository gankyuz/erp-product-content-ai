"""Stage 2 — clean attributes and detect data issues (RN-01). Domain service.

Required and recommended attributes come from ``config/catalog.yaml``
(``CatalogRules``), not from code.
"""

from erp_product_content_ai.domain.catalog.normalization.attributes import (
    AttributeReading,
    clean_text,
    is_empty,
    map_attributes,
)
from erp_product_content_ai.domain.catalog.normalization.categories import resolve_category
from erp_product_content_ai.domain.catalog.normalization.completeness import check_completeness
from erp_product_content_ai.domain.catalog.normalization.contradictions import (
    ORDERED_PAIRS,
    check_ordered_measures,
    merge_readings,
)
from erp_product_content_ai.domain.catalog.normalization.normalize import normalize

__all__ = [
    "ORDERED_PAIRS",
    "AttributeReading",
    "check_completeness",
    "check_ordered_measures",
    "clean_text",
    "is_empty",
    "map_attributes",
    "merge_readings",
    "normalize",
    "resolve_category",
]
