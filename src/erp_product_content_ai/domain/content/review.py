"""Routing and human review decisions (stages 5–6)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.shared import Channel, Sku


class ReviewDecision(StrEnum):
    AUTO_APPROVED = "auto_approved"
    PENDING = "pending"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"


class RejectionReason(StrEnum):
    INVENTED_FACT = "invented_fact"
    WRONG_TONE = "wrong_tone"
    GENERIC_TEXT = "generic_text"
    BAD_SOURCE_DATA = "bad_source_data"
    POLICY_VIOLATION = "policy_violation"
    OTHER = "other"


class ReviewRecord(BaseModel):
    sku: Sku
    channel: Channel
    decision: ReviewDecision
    routing_reasons: list[str] = Field(default_factory=list)  # why it went to the queue
    original: ContentDraft
    edited: ContentDraft | None = None
    rejection_reason: RejectionReason | None = None
    reviewer: str | None = None
    review_seconds: float | None = None
    decided_at: datetime | None = None

    @property
    def publishable(self) -> ContentDraft | None:
        if self.decision in (ReviewDecision.AUTO_APPROVED, ReviewDecision.APPROVED):
            return self.original
        if self.decision == ReviewDecision.EDITED:
            return self.edited
        return None
