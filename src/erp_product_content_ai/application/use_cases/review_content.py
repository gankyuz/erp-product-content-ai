"""Human review queue actions (stage 6, RN-08).  Task: T08.

Approve, edit (the edited text goes through the deterministic policies again;
with errors the edit is not saved; the fidelity judge is not called, the
reviewer is the judge: ADR 0009, decision 3) and reject (a RejectionReason is
required). Every edit is kept as a style example (RN-08).
"""

from __future__ import annotations

from dataclasses import dataclass

from erp_product_content_ai.application.ports import Clock, ContentRepository
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ContentDraft,
    RejectionReason,
)
from erp_product_content_ai.domain.shared import Channel, Sku


@dataclass(frozen=True)
class ReviewContent:
    repository: ContentRepository
    clock: Clock
    channel_rules: ChannelRules
    blocked_terms: BlockedTerms

    def approve(self, sku: Sku, channel: Channel) -> None:
        raise NotImplementedError("T08")

    def edit(self, sku: Sku, channel: Channel, draft: ContentDraft) -> None:
        raise NotImplementedError("T08")

    def reject(self, sku: Sku, channel: Channel, reason: RejectionReason) -> None:
        raise NotImplementedError("T08")
