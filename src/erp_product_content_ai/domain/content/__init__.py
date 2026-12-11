"""Content context: drafts, findings, review, content rules and the ``ContentItem`` aggregate.

Policies (RN-02, RN-03, RN-04) and routing (RN-05, RN-06) are the domain
services in ``content.policies``. Depends on ``catalog`` and ``shared``.
Modules inside this context import each other by submodule, never through
this package, so the aggregate can use the policies without import cycles.
"""

from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import (
    FINDING_MESSAGE_CODES,
    FindingSeverity,
    ValidationFinding,
    ValidationReport,
)
from erp_product_content_ai.domain.content.item import (
    PUBLISHABLE,
    ApprovalBlockedError,
    ContentItem,
    ContentState,
    InvalidEditError,
    PublicationOutcome,
)
from erp_product_content_ai.domain.content.policies.routing import (
    RoutingReason,
    RoutingReasonCode,
)
from erp_product_content_ai.domain.content.review import (
    RejectionReason,
    ReviewDecision,
    ReviewStamp,
)
from erp_product_content_ai.domain.content.rules import (
    BlockedTerm,
    BlockedTerms,
    ChannelLimits,
    ChannelRules,
    MetaPolicy,
    ProofCondition,
    ReviewPolicy,
    TitleFormat,
)

__all__ = [
    "FINDING_MESSAGE_CODES",
    "PUBLISHABLE",
    "ApprovalBlockedError",
    "BlockedTerm",
    "BlockedTerms",
    "ChannelLimits",
    "ChannelRules",
    "ContentDraft",
    "ContentItem",
    "ContentState",
    "FindingSeverity",
    "InvalidEditError",
    "MetaPolicy",
    "ProofCondition",
    "PublicationOutcome",
    "RejectionReason",
    "ReviewDecision",
    "ReviewPolicy",
    "ReviewStamp",
    "RoutingReason",
    "RoutingReasonCode",
    "TitleFormat",
    "ValidationFinding",
    "ValidationReport",
]
