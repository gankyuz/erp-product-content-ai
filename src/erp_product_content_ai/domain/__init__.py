"""Domain contracts shared by every pipeline stage (ADR 0001, ADR 0007).

Pure data types, no I/O. Changing anything here requires an ADR.
Import from this package, not from its submodules:

    from erp_product_content_ai.domain import NormalizedProduct
"""

from erp_product_content_ai.domain.content import Channel, GeneratedContent
from erp_product_content_ai.domain.findings import (
    FindingSeverity,
    ValidationFinding,
    ValidationReport,
)
from erp_product_content_ai.domain.products import (
    AttributeValue,
    DataIssue,
    IssueSeverity,
    NormalizedAttribute,
    NormalizedProduct,
    RawProduct,
)
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.reviews import (
    RejectionReason,
    ReviewDecision,
    ReviewRecord,
)

__all__ = [
    "AttributeValue",
    "Channel",
    "DataIssue",
    "FindingSeverity",
    "GeneratedContent",
    "IssueSeverity",
    "NormalizedAttribute",
    "NormalizedProduct",
    "PublishResult",
    "RawProduct",
    "RejectionReason",
    "ReviewDecision",
    "ReviewRecord",
    "ValidationFinding",
    "ValidationReport",
]
