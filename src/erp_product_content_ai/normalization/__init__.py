"""Stage 2 — clean attributes and detect data issues (RN-01).

Required and recommended attributes come from ``config/catalog.yaml``
(``CatalogConfig``), not from code.
"""

from erp_product_content_ai.normalization.attributes import (
    AttributeReading,
    clean_text,
    is_empty,
    map_attributes,
)
from erp_product_content_ai.normalization.categories import resolve_category
from erp_product_content_ai.normalization.completeness import check_completeness
from erp_product_content_ai.normalization.contradictions import (
    ORDERED_PAIRS,
    check_ordered_measures,
    merge_readings,
)
from erp_product_content_ai.normalization.issues import IssueCode
from erp_product_content_ai.normalization.normalize import normalize
from erp_product_content_ai.normalization.units import (
    Measure,
    UnitError,
    parse_number,
    to_canonical,
)

__all__ = [
    "ORDERED_PAIRS",
    "AttributeReading",
    "IssueCode",
    "Measure",
    "UnitError",
    "check_completeness",
    "check_ordered_measures",
    "clean_text",
    "is_empty",
    "map_attributes",
    "merge_readings",
    "normalize",
    "parse_number",
    "resolve_category",
    "to_canonical",
]
