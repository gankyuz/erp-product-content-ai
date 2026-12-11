"""Review queue actions (T08, RN-08, ADR 0005, ADR 0009 decision 3 and section 7.5)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from erp_product_content_ai.application.use_cases import (
    ContentNotFoundError,
    ReviewContent,
    ReviewRun,
)
from erp_product_content_ai.domain.content import (
    ApprovalBlockedError,
    ContentItem,
    ContentState,
    InvalidEditError,
    RejectionReason,
)
from erp_product_content_ai.domain.shared import Channel, DomainError
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules
from tests.builders import a_content_item, a_draft, a_product
from tests.fakes import FixedClock, InMemoryContentRepository

S = ContentState
NOW = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
INVENTED = "Suporta até 90 graus."  # RN-02 error: 90 is not in the attributes


def _pending(sku: str = "CAN-001") -> ContentItem:
    product = a_product().with_sku(sku).priced_at(999.0).build()
    return a_content_item().for_product(product).in_state(S.PENDING_REVIEW).build()


def _review(*items: ContentItem) -> tuple[ReviewContent, InMemoryContentRepository]:
    repo = InMemoryContentRepository()
    for item in items:
        repo.save(item)
    review = ReviewContent(
        repository=repo,
        clock=FixedClock(NOW),
        channel_rules=load_channel_rules(),
        blocked_terms=load_blocked_terms(),
    )
    return review, repo


def _decide(review: ReviewContent, item: ContentItem) -> ReviewRun:
    return review.decide(item.sku, item.channel).by("ana")


# --- reading the queue --------------------------------------------------------


def test_queue_lists_the_pending_items() -> None:
    first, second = _pending("A-1"), _pending("B-2")
    review, _ = _review(first, a_content_item().in_state(S.AUTO_APPROVED).build(), second)
    assert review.queue() == [first, second]


def test_open_gives_the_item_and_the_time_it_was_shown() -> None:
    item = _pending()
    review, _ = _review(item)
    opened = review.open(item.sku, item.channel)
    assert (opened.item, opened.opened_at) == (item, NOW)


def test_open_unknown_item_raises() -> None:
    review, _ = _review()
    with pytest.raises(ContentNotFoundError, match="no content for X/site"):
        review.open("X", Channel.SITE)


# --- approve ------------------------------------------------------------------


def test_rn11_approving_an_item_with_errors_is_refused_and_nothing_is_saved() -> None:
    product = a_product().with_sku("ERR-1").priced_at(999.0).build()
    item = (
        a_content_item()
        .for_product(product)
        .with_extra_text(INVENTED)
        .in_state(S.PENDING_REVIEW)
        .build()
    )
    review, repo = _review(item)
    with pytest.raises(ApprovalBlockedError) as refused:
        _decide(review, item).approve().execute()
    assert [f.check for f in refused.value.findings] == ["numbers_in_source"]
    assert repo.get(item.sku, item.channel) == item


def test_approve_saves_the_item_with_reviewer_time_and_seconds() -> None:
    item = _pending()
    review, repo = _review(item)
    decided = _decide(review, item).opened_at(NOW - timedelta(seconds=42)).approve().execute()
    assert decided.state == S.APPROVED
    assert decided.review is not None
    assert (decided.review.reviewer, decided.review.decided_at) == ("ana", NOW)
    assert decided.review.review_seconds == 42.0
    assert repo.get(item.sku, item.channel) == decided
    assert review.queue() == []


def test_review_seconds_is_none_when_the_opening_was_not_given() -> None:
    item = _pending()
    review, _ = _review(item)
    decided = _decide(review, item).approve().execute()
    assert decided.review is not None and decided.review.review_seconds is None


def test_review_seconds_is_none_when_opened_after_the_decision() -> None:
    item = _pending()
    review, _ = _review(item)
    later = NOW + timedelta(seconds=5)
    decided = _decide(review, item).opened_at(later).approve().execute()
    assert decided.review is not None and decided.review.review_seconds is None


# --- edit ---------------------------------------------------------------------


def test_rn08_edit_keeps_the_generated_and_the_edited_text() -> None:
    item = _pending()
    review, repo = _review(item)
    new = a_draft().for_product(item.product).with_text("title", "Caneca Aurora").build()
    decided = _decide(review, item).edit(new).execute()
    assert decided.state == S.EDITED
    assert (decided.draft, decided.edited_draft) == (item.draft, new)
    assert repo.get(item.sku, item.channel) == decided


def test_edit_with_a_policy_error_raises_and_saves_nothing() -> None:
    item = _pending()
    review, repo = _review(item)
    bad = a_draft().for_product(item.product).with_extra_text(INVENTED).build()
    with pytest.raises(InvalidEditError) as raised:
        _decide(review, item).edit(bad).execute()
    assert [f.rule for f in raised.value.findings] == ["RN-02"]
    assert repo.get(item.sku, item.channel) == item  # still pending, untouched


def test_edit_uses_the_policies_of_the_item_channel() -> None:
    product = a_product().priced_at(999.0).build()
    item = (
        a_content_item()
        .for_product(product)
        .on_channel(Channel.MARKETPLACE)
        .in_state(S.PENDING_REVIEW)
        .build()
    )
    review, _ = _review(item)
    shouting = (
        a_draft()
        .for_product(product)
        .on_channel(Channel.MARKETPLACE)
        .with_text("title", "Caneca!")  # "!" is forbidden only in marketplace titles (R01)
        .build()
    )
    with pytest.raises(InvalidEditError, match="title"):
        _decide(review, item).edit(shouting).execute()


def test_edit_for_another_item_fails_on_the_call() -> None:
    item = _pending()
    review, _ = _review(item)
    other = a_draft().for_product(item.product).on_channel(Channel.EMAIL).build()
    with pytest.raises(DomainError, match="edit for CAN-001/email given to CAN-001/site"):
        _decide(review, item).edit(other)


# --- reject -------------------------------------------------------------------


def test_rn08_reject_saves_the_reason() -> None:
    item = _pending()
    review, repo = _review(item)
    decided = _decide(review, item).reject(RejectionReason.INVENTED_FACT).execute()
    assert decided.state == S.REJECTED
    assert decided.rejection_reason == RejectionReason.INVENTED_FACT
    assert repo.get(item.sku, item.channel) == decided


@pytest.mark.parametrize("reason", [None, "", "não gostei"])
def test_rn08_reject_without_a_reason_fails_on_the_call(reason: object) -> None:
    item = _pending()
    review, repo = _review(item)
    with pytest.raises(DomainError, match="RN-08"):
        _decide(review, item).reject(reason)  # type: ignore[arg-type]
    assert repo.get(item.sku, item.channel) == item


# --- state and lookup errors --------------------------------------------------


def test_decision_on_an_item_not_in_the_queue_is_refused_and_not_saved() -> None:
    item = a_content_item().in_state(S.AUTO_APPROVED).build()
    review, repo = _review(item)
    with pytest.raises(DomainError, match="cannot be approved in state auto_approved"):
        _decide(review, item).approve().execute()
    assert repo.get(item.sku, item.channel) == item


def test_decision_on_unknown_item_raises() -> None:
    review, _ = _review()
    with pytest.raises(ContentNotFoundError):
        review.decide("X", Channel.SITE).by("ana").approve().execute()


# --- fluent run: immutability and failing early -------------------------------


def test_chain_does_not_change_the_original_and_saves_nothing_before_execute() -> None:
    item = _pending()
    review, repo = _review(item)
    start = review.decide(item.sku, item.channel)
    configured = start.by("ana").opened_at(NOW).approve()
    assert (start.reviewer, start.opened, start.action) == (None, None, None)
    assert configured is not start
    assert repo.get(item.sku, item.channel) == item


@pytest.mark.parametrize(
    ("run", "message"),
    [
        (lambda r: r.approve(), "call by()"),
        (lambda r: r.by("ana"), r"call approve\(\), edit\(\) or reject\(\)"),
    ],
    ids=["no-reviewer", "no-action"],
)
def test_execute_says_what_is_missing(run: object, message: str) -> None:
    item = _pending()
    review, _ = _review(item)
    with pytest.raises(ValueError, match=message):
        run(review.decide(item.sku, item.channel)).execute()  # type: ignore[operator]


def test_invalid_arguments_fail_on_the_call() -> None:
    item = _pending()
    review, _ = _review(item)
    run = review.decide(item.sku, item.channel)
    with pytest.raises(ValueError, match="reviewer's name"):
        run.by("  ")
    with pytest.raises(ValueError, match="time zone"):
        run.opened_at(datetime(2026, 12, 6, 15, 0))
    with pytest.raises(ValueError, match="already approve"):
        run.approve().reject(RejectionReason.OTHER)
