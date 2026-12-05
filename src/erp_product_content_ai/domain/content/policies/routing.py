"""Stage 5 — review by exception: auto-approval or the human queue (RN-05, RN-06).

Used by ``ContentItem.routed``. The human review queue (stage 6, FastAPI +
HTMX, ADR 0005) is T08.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.findings import ValidationReport
from erp_product_content_ai.domain.content.review import ReviewDecision
from erp_product_content_ai.domain.content.rules import ReviewPolicy


class Routing(BaseModel):
    model_config = ConfigDict(frozen=True)

    decision: ReviewDecision
    reasons: tuple[str, ...] = ()  # why it goes to the queue; empty when auto-approved


def route(product: Product, report: ValidationReport, policy: ReviewPolicy) -> Routing:
    reasons: list[str] = []
    if report.errors:
        reasons.append(f"{len(report.errors)} validation error(s)")
    if report.warnings:
        reasons.append(f"{len(report.warnings)} validation warning(s)")
    if product.category in policy.sensitive_categories:
        reasons.append(f"sensitive category: {product.category}")
    if product.price >= policy.price_threshold:
        reasons.append(f"price >= {policy.price_threshold}")

    decision = ReviewDecision.PENDING if reasons else ReviewDecision.AUTO_APPROVED
    return Routing(decision=decision, reasons=tuple(reasons))
