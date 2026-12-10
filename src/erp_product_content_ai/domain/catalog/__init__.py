"""Catalog context: products, attributes, measures, categories and data issues.

Normalization (stage 2) is the domain service in ``catalog.normalization``.
Depends only on ``shared``.
"""

from erp_product_content_ai.domain.catalog.attribute import (
    Attribute,
    AttributeKind,
    AttributeValue,
)
from erp_product_content_ai.domain.catalog.category import CategoryKey
from erp_product_content_ai.domain.catalog.issues import (
    ISSUE_MESSAGE_CODES,
    DataIssue,
    IssueCode,
    IssueSeverity,
    issue,
)
from erp_product_content_ai.domain.catalog.measure import (
    Measure,
    UnitError,
    UnitErrorReason,
    parse_number,
    to_canonical,
    unit_factor,
)
from erp_product_content_ai.domain.catalog.product import Product, RawProduct
from erp_product_content_ai.domain.catalog.rules import AttributeDef, CatalogRules, CategoryDef

__all__ = [
    "ISSUE_MESSAGE_CODES",
    "Attribute",
    "AttributeDef",
    "AttributeKind",
    "AttributeValue",
    "CatalogRules",
    "CategoryDef",
    "CategoryKey",
    "DataIssue",
    "IssueCode",
    "IssueSeverity",
    "Measure",
    "Product",
    "RawProduct",
    "UnitError",
    "UnitErrorReason",
    "issue",
    "parse_number",
    "to_canonical",
    "unit_factor",
]
