"""Stage 5 — review by exception: auto-approval or the human queue (RN-05, RN-06).

Used by ``ContentItem.routed``. The human review queue (stage 6, FastAPI +
HTMX, ADR 0005) is T08. Each reason is a code with its values
(``RoutingReason``), so each interface words it in its own language (ADR 0010).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.findings import ValidationReport
from erp_product_content_ai.domain.content.review import ReviewDecision
from erp_product_content_ai.domain.content.rules import ReviewPolicy
from erp_product_content_ai.domain.shared import MessageParams


class RoutingReasonCode(StrEnum):
    VALIDATION_ERRORS = "validation_errors"  # {"count"}
    VALIDATION_WARNINGS = "validation_warnings"  # {"count"}
    SENSITIVE_CATEGORY = "sensitive_category"  # {"category"} (RN-05)
    PRICE_THRESHOLD = "price_threshold"  # {"price", "threshold"} (RN-06)


class RoutingReason(BaseModel):
    """Why a content goes to the human queue: a code and the values behind it."""

    model_config = ConfigDict(frozen=True)

    code: RoutingReasonCode
    params: MessageParams = Field(default_factory=dict)

    @property
    def message(self) -> str:
        """Technical English, for logs and tests (not shown on screens)."""
        p = self.params
        match self.code:
            case RoutingReasonCode.VALIDATION_ERRORS:
                return f"{p['count']} validation error(s)"
            case RoutingReasonCode.VALIDATION_WARNINGS:
                return f"{p['count']} validation warning(s)"
            case RoutingReasonCode.SENSITIVE_CATEGORY:
                return f"sensitive category: {p['category']}"
            case RoutingReasonCode.PRICE_THRESHOLD:
                return f"price >= {p['threshold']}"


class Routing(BaseModel):
    model_config = ConfigDict(frozen=True)

    decision: ReviewDecision
    reasons: tuple[RoutingReason, ...] = ()  # why it goes to the queue; empty when auto-approved


def route(product: Product, report: ValidationReport, policy: ReviewPolicy) -> Routing:
    reasons: list[RoutingReason] = []
    if report.errors:
        reasons.append(
            RoutingReason(
                code=RoutingReasonCode.VALIDATION_ERRORS, params={"count": len(report.errors)}
            )
        )
    if report.warnings:
        reasons.append(
            RoutingReason(
                code=RoutingReasonCode.VALIDATION_WARNINGS, params={"count": len(report.warnings)}
            )
        )
    if product.category in policy.sensitive_categories:
        reasons.append(
            RoutingReason(
                code=RoutingReasonCode.SENSITIVE_CATEGORY, params={"category": product.category}
            )
        )
    if product.price >= policy.price_threshold:
        reasons.append(
            RoutingReason(
                code=RoutingReasonCode.PRICE_THRESHOLD,
                params={"price": product.price, "threshold": policy.price_threshold},
            )
        )

    decision = ReviewDecision.PENDING if reasons else ReviewDecision.AUTO_APPROVED
    return Routing(decision=decision, reasons=tuple(reasons))
