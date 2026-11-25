"""Stage 2 — clean attributes and detect data issues (RN-01)."""

from erp_product_content_ai.normalization.attributes import (
    AttributeReading,
    clean_text,
    is_empty,
    map_attributes,
)
from erp_product_content_ai.normalization.categories import resolve_category
from erp_product_content_ai.normalization.issues import IssueCode
from erp_product_content_ai.normalization.normalize import REQUIRED_ATTRIBUTES, normalize
from erp_product_content_ai.normalization.units import (
    Measure,
    UnitError,
    parse_number,
    to_canonical,
)

__all__ = [
    "REQUIRED_ATTRIBUTES",
    "AttributeReading",
    "IssueCode",
    "Measure",
    "UnitError",
    "clean_text",
    "is_empty",
    "map_attributes",
    "normalize",
    "parse_number",
    "resolve_category",
    "to_canonical",
]
