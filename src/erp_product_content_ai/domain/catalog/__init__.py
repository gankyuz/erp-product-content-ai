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
from erp_product_content_ai.domain.catalog.completeness import (
    LOW_COMPLETENESS,
    Completeness,
    completeness,
    product_type_of,
)
from erp_product_content_ai.domain.catalog.issues import (
    ISSUE_MESSAGE_CODES,
    DataIssue,
    IssueCode,
    IssueSeverity,
    issue,
)
from erp_product_content_ai.domain.catalog.knowledge import (
    KnowledgeBase,
    KnowledgeEntry,
    KnowledgeScope,
    KnowledgeStatus,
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
from erp_product_content_ai.domain.catalog.rules import (
    PRODUCT_TYPE,
    AttributeDef,
    CatalogRules,
    CategoryDef,
    ProductTypeDef,
    same_value,
)

__all__ = [
    "ISSUE_MESSAGE_CODES",
    "LOW_COMPLETENESS",
    "PRODUCT_TYPE",
    "Attribute",
    "AttributeDef",
    "AttributeKind",
    "AttributeValue",
    "CatalogRules",
    "CategoryDef",
    "CategoryKey",
    "Completeness",
    "DataIssue",
    "IssueCode",
    "IssueSeverity",
    "KnowledgeBase",
    "KnowledgeEntry",
    "KnowledgeScope",
    "KnowledgeStatus",
    "Measure",
    "Product",
    "ProductTypeDef",
    "RawProduct",
    "UnitError",
    "UnitErrorReason",
    "completeness",
    "issue",
    "parse_number",
    "product_type_of",
    "same_value",
    "to_canonical",
    "unit_factor",
]
