"""Human review queue actions (stage 6, RN-08).  Task: T08.

Approve, edit (the edited text goes through the deterministic policies of its
channel again; with errors ``InvalidEditError`` is raised and nothing is saved;
the fidelity judge is not called, the reviewer is the judge: ADR 0009,
decision 3) and reject (a ``RejectionReason`` is required, RN-08). The edited
text is kept next to the generated one, as a style example (RN-08).

A decision is a fluent run (ADR 0009, 7.5) that ends in ``execute()``:

    item = (
        app.review_content()
        .decide(sku, Channel.SITE)
        .by("ana")
        .opened_at(shown)  # review_seconds = decision time - shown (ADR 0005)
        .reject(RejectionReason.INVENTED_FACT)
        .execute()
    )

Nothing is read or saved before ``execute()``. The decision is recorded on the
item as a ``ReviewStamp`` (reviewer, decision time from the ``Clock``,
review_seconds).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Self

from erp_product_content_ai.application.ports import Clock, ContentRepository
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ContentDraft,
    ContentItem,
    RejectionReason,
    ReviewStamp,
)
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.shared import Channel, DomainError, Sku


class ContentNotFoundError(LookupError):
    """No content stored for this SKU and channel."""

    def __init__(self, sku: Sku, channel: Channel) -> None:
        super().__init__(f"no content for {sku}/{channel.value}")
        self.sku = sku
        self.channel = channel


class ReviewAction(StrEnum):
    APPROVE = "approve"
    EDIT = "edit"
    REJECT = "reject"


@dataclass(frozen=True)
class OpenedItem:
    """An item as shown to the reviewer, with the moment it was shown."""

    item: ContentItem
    opened_at: datetime


@dataclass(frozen=True)
class ReviewContent:
    repository: ContentRepository
    clock: Clock
    channel_rules: ChannelRules
    blocked_terms: BlockedTerms

    def queue(self) -> list[ContentItem]:
        """Content waiting for a human, in a stable order (arrival)."""
        return self.repository.pending()

    def open(self, sku: Sku, channel: Channel) -> OpenedItem:
        """The item, and now as the start of its review time. Raises ContentNotFoundError."""
        item = self.repository.get(sku, channel)
        if item is None:
            raise ContentNotFoundError(sku, channel)
        return OpenedItem(item=item, opened_at=self.clock.now())

    def policies_for(self, channel: Channel) -> PolicySet:
        """The deterministic policies an edit on ``channel`` goes through."""
        return PolicySet.standard_for(channel, self.channel_rules, self.blocked_terms)

    def decide(self, sku: Sku, channel: Channel) -> ReviewRun:
        """Start a decision on one item; ``execute()`` applies and saves it."""
        return ReviewRun(use_case=self, sku=sku, channel=channel)


@dataclass(frozen=True)
class ReviewRun:
    """Immutable configuration of one review decision; ``execute()`` is the final operation."""

    use_case: ReviewContent
    sku: Sku
    channel: Channel
    reviewer: str | None = None
    opened: datetime | None = None
    action: ReviewAction | None = None
    draft: ContentDraft | None = None
    reason: RejectionReason | None = None

    def by(self, reviewer: str) -> Self:
        if not reviewer.strip():
            raise ValueError("by() needs the reviewer's name")
        return replace(self, reviewer=reviewer.strip())

    def opened_at(self, when: datetime) -> Self:
        """When the item was shown to the reviewer; review_seconds counts from here."""
        if when.tzinfo is None:
            raise ValueError("opened_at() needs a time with a time zone")
        return replace(self, opened=when)

    def approve(self) -> Self:
        return self._deciding(ReviewAction.APPROVE)

    def edit(self, draft: ContentDraft) -> Self:
        """The reviewer's text; revalidated by ``execute()`` (ADR 0009, decision 3)."""
        if (draft.sku, draft.channel) != (self.sku, self.channel):
            raise DomainError(
                f"edit for {draft.sku}/{draft.channel.value} given to "
                f"{self.sku}/{self.channel.value}"
            )
        return replace(self._deciding(ReviewAction.EDIT), draft=draft)

    def reject(self, reason: RejectionReason) -> Self:
        """RN-08: a rejection needs one of the RejectionReason values."""
        if not isinstance(reason, RejectionReason):
            raise DomainError(
                f"RN-08: a rejection needs a RejectionReason "
                f"({', '.join(r.value for r in RejectionReason)}), got {reason!r}"
            )
        return replace(self._deciding(ReviewAction.REJECT), reason=reason)

    def missing(self) -> list[str]:
        """Calls still needed before ``execute()``."""
        out = []
        if self.reviewer is None:
            out.append("by()")
        if self.action is None:
            out.append("approve(), edit() or reject()")
        return out

    def execute(self) -> ContentItem:
        """Apply the decision and save the item; returns the decided item.

        Raises ContentNotFoundError, DomainError for an item not in the queue,
        and InvalidEditError (nothing saved) for an edit that breaks a policy.
        """
        missing = self.missing()
        if missing:
            raise ValueError(f"review decision is not configured: call {', '.join(missing)}")
        assert self.reviewer is not None
        uc = self.use_case
        item = uc.repository.get(self.sku, self.channel)
        if item is None:
            raise ContentNotFoundError(self.sku, self.channel)
        now = uc.clock.now()
        seconds = None if self.opened is None else (now - self.opened).total_seconds()
        if seconds is not None and seconds < 0:  # opened "after" the decision: not measured
            seconds = None
        stamp = ReviewStamp(reviewer=self.reviewer, decided_at=now, review_seconds=seconds)
        if self.action == ReviewAction.APPROVE:
            decided = item.approved(stamp=stamp)
        elif self.action == ReviewAction.EDIT:
            assert self.draft is not None
            decided = item.edited(self.draft, uc.policies_for(self.channel), stamp=stamp)
        else:
            assert self.reason is not None
            decided = item.rejected(self.reason, stamp=stamp)
        uc.repository.save(decided)
        return decided

    def _deciding(self, action: ReviewAction) -> Self:
        if self.action is not None:
            raise ValueError(
                f"this decision is already {self.action.value}(); start another with decide()"
            )
        return replace(self, action=action)
