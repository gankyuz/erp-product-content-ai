"""The ``ContentItem`` aggregate: a draft with its whole life cycle (ADR 0009, section 4).

Immutable. Every transition returns a new item and checks that it is allowed;
an invalid transition raises ``DomainError`` and leaves the item as it was.

    item = (
        ContentItem.generated(product, draft)
        .validated(policies.check(product, draft))
        .routed(review_policy)
    )
    item = item.edited(new_draft, policies)  # revalidates; DomainError on errors
    item = item.published(result)  # only if auto-approved, approved or edited (RN-07)

States::

    GENERATED --validated--> VALIDATED --repaired (once, RN-09)--> GENERATED
    VALIDATED --routed--> AUTO_APPROVED | PENDING_REVIEW          (RN-05, RN-06)
    PENDING_REVIEW --approved--> APPROVED                         (only without errors, RN-11)
    PENDING_REVIEW --edited--> EDITED                             (revalidated)
    PENDING_REVIEW --rejected--> REJECTED                         (reason, RN-08)
    (the three review transitions take an optional ``ReviewStamp``: who, when, how fast)
    AUTO_APPROVED | APPROVED | EDITED --published--> PUBLISHED    (RN-07)
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, model_validator

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import ValidationFinding, ValidationReport
from erp_product_content_ai.domain.content.policies.policy_set import PolicySet
from erp_product_content_ai.domain.content.policies.routing import RoutingReason, route
from erp_product_content_ai.domain.content.review import (
    RejectionReason,
    ReviewDecision,
    ReviewStamp,
)
from erp_product_content_ai.domain.content.rules import ReviewPolicy
from erp_product_content_ai.domain.shared import Channel, DomainError

MAX_REPAIRS = 1  # RN-09


class ContentState(StrEnum):
    GENERATED = "generated"
    VALIDATED = "validated"
    AUTO_APPROVED = "auto_approved"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"
    PUBLISHED = "published"


PUBLISHABLE = frozenset({ContentState.AUTO_APPROVED, ContentState.APPROVED, ContentState.EDITED})
_VALIDATED_OR_LATER = frozenset(ContentState) - {ContentState.GENERATED}
_BEFORE_DECISION = frozenset(
    {
        ContentState.GENERATED,
        ContentState.VALIDATED,
        ContentState.AUTO_APPROVED,
        ContentState.PENDING_REVIEW,
    }
)


class InvalidEditError(DomainError):
    """The edited text breaks a deterministic policy; the edit is not saved (decision 3)."""

    def __init__(self, findings: Sequence[ValidationFinding]) -> None:
        self.findings = tuple(findings)
        listed = "; ".join(f"{f.rule} {f.check}: {f.message}" for f in self.findings)
        super().__init__(f"the edited text has {len(self.findings)} error(s): {listed}")


class ApprovalBlockedError(DomainError):
    """RN-11: content with an ``error`` finding cannot be approved as it is.

    The reviewer edits it (the text is revalidated) or rejects it. Warnings do
    not block the approval.
    """

    def __init__(self, sku: str, channel: Channel, findings: Sequence[ValidationFinding]) -> None:
        self.sku = sku
        self.channel = channel
        self.findings = tuple(findings)
        listed = "; ".join(f"{f.rule} {f.check}: {f.message}" for f in self.findings)
        super().__init__(
            f"RN-11: {sku}/{channel.value} has {len(self.findings)} error(s) and cannot be "
            f"approved; edit or reject it ({listed})"
        )


class PublicationOutcome(Protocol):
    """What ``published()`` needs from a publication result.

    ``domain.publishing.PublishResult`` satisfies it; declared here so the
    content context does not depend on publishing.
    """

    @property
    def sku(self) -> str: ...

    @property
    def channel(self) -> Channel: ...

    @property
    def dry_run(self) -> bool: ...

    @property
    def success(self) -> bool: ...


class ContentItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    product: Product
    draft: ContentDraft  # the last generated draft (after a repair, the repaired one)
    state: ContentState
    report: ValidationReport | None = None  # validation of ``draft``
    repairs: int = 0
    routing_reasons: tuple[RoutingReason, ...] = ()
    edited_draft: ContentDraft | None = None  # the reviewer's text (RN-08: style example)
    rejection_reason: RejectionReason | None = None
    review: ReviewStamp | None = None  # who decided in the queue, when, how fast (T08)

    @model_validator(mode="after")
    def _consistent(self) -> ContentItem:
        if not 0 <= self.repairs <= MAX_REPAIRS:
            raise ValueError(f"RN-09: at most {MAX_REPAIRS} repair, got {self.repairs}")
        if self.state in _VALIDATED_OR_LATER and self.report is None:
            raise ValueError(f"a {self.state.value} item needs its validation report")
        if (self.state == ContentState.REJECTED) != (self.rejection_reason is not None):
            raise ValueError("RN-08: a rejection reason goes with, and only with, REJECTED")
        if self.state in _BEFORE_DECISION and self.review is not None:
            raise ValueError(f"a {self.state.value} item has no review decision yet")
        _same_target(self.product, self.draft)
        if self.edited_draft is not None:
            _same_target(self.product, self.edited_draft, self.draft.channel)
        return self

    # -- identity -----------------------------------------------------------

    @property
    def sku(self) -> str:
        return self.draft.sku

    @property
    def channel(self) -> Channel:
        return self.draft.channel

    @property
    def publishable(self) -> ContentDraft | None:
        """The text that may go to the ERP now (RN-07), or None."""
        if self.state in (ContentState.AUTO_APPROVED, ContentState.APPROVED):
            return self.draft
        if self.state == ContentState.EDITED:
            return self.edited_draft
        return None

    @property
    def approval_blockers(self) -> tuple[ValidationFinding, ...]:
        """RN-11: the ``error`` findings that keep the text from being approved as it is."""
        return tuple(self.report.errors) if self.report is not None else ()

    # -- transitions --------------------------------------------------------

    @classmethod
    def generated(cls, product: Product, draft: ContentDraft) -> ContentItem:
        if not product.ready_for_generation:
            raise DomainError(f"RN-01: {product.sku} has blocking data issues; no content")
        return cls(product=product, draft=draft, state=ContentState.GENERATED)

    def validated(self, report: ValidationReport) -> ContentItem:
        self._require(ContentState.GENERATED, action="validated")
        if (report.sku, report.channel) != (self.sku, self.channel):
            raise DomainError(
                f"report for {report.sku}/{report.channel.value} given to "
                f"{self.sku}/{self.channel.value}"
            )
        return self._to(ContentState.VALIDATED, report=report)

    def repaired(self, draft: ContentDraft) -> ContentItem:
        """RN-09: one new generation with the errors; it must be validated again."""
        self._require(ContentState.VALIDATED, action="repaired")
        assert self.report is not None
        if not self.report.errors:
            raise DomainError("RN-09: only content with validation errors is repaired")
        if self.repairs >= MAX_REPAIRS:
            raise DomainError(f"RN-09: at most {MAX_REPAIRS} repair; route it to review instead")
        _same_target(self.product, draft, self.channel)
        return self._to(ContentState.GENERATED, draft=draft, report=None, repairs=self.repairs + 1)

    def routed(self, policy: ReviewPolicy) -> ContentItem:
        """RN-05, RN-06: auto-approval only when nothing calls for a human."""
        self._require(ContentState.VALIDATED, action="routed")
        assert self.report is not None
        routing = route(self.product, self.report, policy)
        state = (
            ContentState.AUTO_APPROVED
            if routing.decision == ReviewDecision.AUTO_APPROVED
            else ContentState.PENDING_REVIEW
        )
        return self._to(state, routing_reasons=routing.reasons)

    def approved(self, *, stamp: ReviewStamp | None = None) -> ContentItem:
        """RN-11: only content without ``error`` findings; warnings may be approved."""
        self._require(ContentState.PENDING_REVIEW, action="approved")
        if self.approval_blockers:
            raise ApprovalBlockedError(self.sku, self.channel, self.approval_blockers)
        return self._to(ContentState.APPROVED, review=stamp)

    def edited(
        self, draft: ContentDraft, policies: PolicySet, *, stamp: ReviewStamp | None = None
    ) -> ContentItem:
        """The reviewer's text goes through the deterministic policies again.

        With any error, ``InvalidEditError`` (a ``DomainError``) carries the
        findings and nothing changes. The fidelity judge is not called: in a
        human edit, the reviewer is the judge (ADR 0009, decision 3).
        """
        self._require(ContentState.PENDING_REVIEW, action="edited")
        _same_target(self.product, draft, self.channel)
        errors = policies.check(self.product, draft).errors
        if errors:
            raise InvalidEditError(errors)
        return self._to(ContentState.EDITED, edited_draft=draft, review=stamp)

    def rejected(self, reason: RejectionReason, *, stamp: ReviewStamp | None = None) -> ContentItem:
        """RN-08: every rejection has a reason."""
        self._require(ContentState.PENDING_REVIEW, action="rejected")
        if not isinstance(reason, RejectionReason):
            raise DomainError(
                f"RN-08: a rejection needs a RejectionReason "
                f"({', '.join(r.value for r in RejectionReason)}), got {reason!r}"
            )
        return self._to(ContentState.REJECTED, rejection_reason=reason, review=stamp)

    def published(self, result: PublicationOutcome) -> ContentItem:
        """RN-07: only approved, edited or auto-approved content, and only a real write."""
        if self.state not in PUBLISHABLE:
            raise DomainError(
                f"RN-07: cannot publish {self.state.value} content; only "
                f"{', '.join(sorted(s.value for s in PUBLISHABLE))}"
            )
        if (result.sku, result.channel) != (self.sku, self.channel):
            raise DomainError(
                f"publication of {result.sku}/{result.channel.value} given to "
                f"{self.sku}/{self.channel.value}"
            )
        if result.dry_run or not result.success:
            raise DomainError("RN-07: a dry run or a failed write does not publish the content")
        return self._to(ContentState.PUBLISHED)

    # -- helpers ------------------------------------------------------------

    def _require(self, state: ContentState, *, action: str) -> None:
        if self.state != state:
            raise DomainError(
                f"{self.sku}/{self.channel.value}: cannot be {action} in state "
                f"{self.state.value}; only from {state.value}"
            )

    def _to(self, state: ContentState, **changes: Any) -> ContentItem:
        return self.model_copy(update={"state": state, **changes})


def _same_target(product: Product, draft: ContentDraft, channel: Channel | None = None) -> None:
    if draft.sku != product.sku:
        raise DomainError(f"draft for {draft.sku} given to product {product.sku}")
    if channel is not None and draft.channel != channel:
        raise DomainError(f"draft for {draft.channel.value} given to {channel.value} content")
