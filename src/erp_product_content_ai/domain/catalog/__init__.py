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
    DataIssue,
    IssueCode,
    IssueSeverity,
    issue,
)
from erp_product_content_ai.domain.catalog.measure import (
    Measure,
    UnitError,
    parse_number,
    to_canonical,
    unit_factor,
)
from erp_product_content_ai.domain.catalog.product import Product, RawProduct
from erp_product_content_ai.domain.catalog.rules import AttributeDef, CatalogRules, CategoryDef

__all__ = [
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
    "issue",
    "parse_number",
    "to_canonical",
    "unit_factor",
]
