"""Stage 5 — route content to auto-approval or human queue.  Task: T07.

Implemented because it is small and pins down RN-05/RN-06. The human
review queue (stage 6, FastAPI + HTMX, ADR 0005) lives in review/web/ (T08).
"""

from __future__ import annotations

from erp_product_content_ai.domain import (
    GeneratedContent,
    NormalizedProduct,
    ReviewDecision,
    ReviewRecord,
    ValidationReport,
)
from erp_product_content_ai.domain.content import ReviewPolicy


def route(
    product: NormalizedProduct,
    content: GeneratedContent,
    report: ValidationReport,
    policy: ReviewPolicy,
) -> ReviewRecord:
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
    return ReviewRecord(
        sku=content.sku,
        channel=content.channel,
        decision=decision,
        routing_reasons=reasons,
        original=content,
    )
