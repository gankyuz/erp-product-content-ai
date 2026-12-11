"""ContentItem: the content life cycle as an immutable aggregate (ADR 0009, section 4)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from erp_product_content_ai.domain.content import (
    ApprovalBlockedError,
    ContentItem,
    ContentState,
    InvalidEditError,
    RejectionReason,
    ReviewStamp,
    RoutingReason,
    RoutingReasonCode,
    ValidationFinding,
    ValidationReport,
)
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel, DomainError
from tests.builders import a_content_item, a_draft, a_product, policies_for, review_policy

S = ContentState
INVENTED = "Suporta até 90 graus."  # RN-02 error: 90 is not in the attributes


def _published_result(item: ContentItem, **change: object) -> PublishResult:
    values: dict[str, object] = {
        "sku": item.sku,
        "channel": item.channel,
        "dry_run": False,
        "success": True,
    }
    return PublishResult.model_validate({**values, **change})


def _with_errors() -> ContentItem:
    return a_content_item().with_extra_text(INVENTED).in_state(S.VALIDATED).build()


# Every transition, called the same way from any state.
TRANSITIONS: dict[str, Callable[[ContentItem], ContentItem]] = {
    "validated": lambda i: i.validated(policies_for(i.channel).check(i.product, i.draft)),
    "repaired": lambda i: i.repaired(a_draft().for_product(i.product).build()),
    "routed": lambda i: i.routed(review_policy()),
    "approved": lambda i: i.approved(),
    "edited": lambda i: i.edited(a_draft().for_product(i.product).build(), policies_for(i.channel)),
    "rejected": lambda i: i.rejected(RejectionReason.GENERIC_TEXT),
    "published": lambda i: i.published(_published_result(i)),
}
VALID_FROM: dict[str, set[ContentState]] = {
    "validated": {S.GENERATED},
    "repaired": {S.VALIDATED},
    "routed": {S.VALIDATED},
    "approved": {S.PENDING_REVIEW},
    "edited": {S.PENDING_REVIEW},
    "rejected": {S.PENDING_REVIEW},
    "published": {S.AUTO_APPROVED, S.APPROVED, S.EDITED},
}


def _item_in(state: ContentState) -> ContentItem:
    if state == S.VALIDATED:
        return _with_errors()  # so that repaired() is valid from VALIDATED
    return a_content_item().in_state(state).build()


# --- valid transitions --------------------------------------------------------


def test_generated_then_validated() -> None:
    product = a_product().build()
    draft = a_draft().for_product(product).build()
    report = policies_for(Channel.SITE).check(product, draft)
    item = ContentItem.generated(product, draft).validated(report)
    assert item.state == S.VALIDATED
    assert item.report == report


def test_rn06_routed_to_auto_approval() -> None:
    item = a_content_item().in_state(S.VALIDATED).build().routed(review_policy())
    assert item.state == S.AUTO_APPROVED
    assert item.routing_reasons == ()


def test_rn05_routed_to_review_with_the_reasons() -> None:
    item = _with_errors().routed(review_policy())
    assert item.state == S.PENDING_REVIEW
    assert item.routing_reasons == (
        RoutingReason(code=RoutingReasonCode.VALIDATION_ERRORS, params={"count": 1}),
    )
    assert item.routing_reasons[0].message == "1 validation error(s)"


def test_approved_from_the_queue() -> None:
    item = a_content_item().in_state(S.PENDING_REVIEW).build().approved()
    assert item.state == S.APPROVED
    assert item.publishable == item.draft


def test_rn11_content_with_an_error_cannot_be_approved() -> None:
    pending = _with_errors().routed(review_policy())
    with pytest.raises(ApprovalBlockedError) as refused:
        pending.approved()
    assert isinstance(refused.value, DomainError)
    assert [f.check for f in refused.value.findings] == ["numbers_in_source"]
    assert "RN-11" in str(refused.value)
    assert pending.approval_blockers == refused.value.findings


def test_rn11_content_with_an_error_can_still_be_edited_or_rejected() -> None:
    pending = _with_errors().routed(review_policy())
    clean = a_draft().for_product(pending.product).build()
    assert pending.edited(clean, policies_for(Channel.SITE)).state == S.EDITED
    assert pending.rejected(RejectionReason.INVENTED_FACT).state == S.REJECTED


def test_rn11_content_with_only_warnings_can_be_approved() -> None:
    product = a_product().priced_at(999.0).build()
    draft = a_draft().for_product(product).build()
    warning = ValidationFinding(
        rule="RN-02", check="cited_attributes", severity="warning", message="not used"
    )
    report = ValidationReport(sku=product.sku, channel=Channel.SITE, findings=[warning])
    pending = ContentItem.generated(product, draft).validated(report).routed(review_policy())
    assert pending.state == S.PENDING_REVIEW and pending.approval_blockers == ()
    assert pending.approved().state == S.APPROVED


def test_edited_from_the_queue_keeps_both_texts() -> None:
    pending = a_content_item().in_state(S.PENDING_REVIEW).build()
    new = a_draft().for_product(pending.product).with_text("title", "Caneca Aurora").build()
    item = pending.edited(new, policies_for(Channel.SITE))
    assert item.state == S.EDITED
    assert item.edited_draft == new
    assert item.draft == pending.draft  # RN-08: the original stays, the edit is the example
    assert item.publishable == new


def test_rn08_rejected_with_a_reason() -> None:
    item = a_content_item().in_state(S.PENDING_REVIEW).build()
    rejected = item.rejected(RejectionReason.INVENTED_FACT)
    assert rejected.state == S.REJECTED
    assert rejected.rejection_reason == RejectionReason.INVENTED_FACT
    assert rejected.publishable is None


@pytest.mark.parametrize("state", [S.AUTO_APPROVED, S.APPROVED, S.EDITED])
def test_rn07_published_from_approved_states(state: ContentState) -> None:
    item = a_content_item().in_state(state).build()
    published = item.published(_published_result(item))
    assert published.state == S.PUBLISHED
    assert published.publishable is None


def test_rn09_repair_goes_back_to_generated_and_needs_validation_again() -> None:
    item = _with_errors()
    repaired = item.repaired(a_draft().for_product(item.product).build())
    assert repaired.state == S.GENERATED
    assert repaired.report is None
    assert repaired.repairs == 1
    revalidated = TRANSITIONS["validated"](repaired)
    assert revalidated.state == S.VALIDATED
    assert revalidated.report is not None and revalidated.report.passed


# --- invalid transitions ------------------------------------------------------

INVALID = [
    (name, state) for name in TRANSITIONS for state in ContentState if state not in VALID_FROM[name]
]


@pytest.mark.parametrize(("name", "state"), INVALID, ids=[f"{n}-from-{s}" for n, s in INVALID])
def test_invalid_transition_raises_domain_error(name: str, state: ContentState) -> None:
    item = _item_in(state)
    with pytest.raises(DomainError):
        TRANSITIONS[name](item)


def test_every_transition_is_valid_from_its_states() -> None:
    for name, states in VALID_FROM.items():
        for state in states:
            assert TRANSITIONS[name](_item_in(state)).state != state, (name, state)


def test_invalid_transition_message_says_what_is_allowed() -> None:
    item = a_content_item().in_state(S.GENERATED).build()
    with pytest.raises(DomainError, match="cannot be approved in state generated"):
        item.approved()


# --- RN-09: at most one repair ------------------------------------------------


def test_rn09_second_repair_is_refused() -> None:
    item = _with_errors()
    still_wrong = a_draft().for_product(item.product).with_extra_text(INVENTED).build()
    once = TRANSITIONS["validated"](item.repaired(still_wrong))
    assert once.report is not None and once.report.errors
    with pytest.raises(DomainError, match="RN-09: at most 1 repair"):
        once.repaired(a_draft().for_product(item.product).build())
    assert once.routed(review_policy()).state == S.PENDING_REVIEW  # RN-09: goes to the queue


def test_rn09_content_without_errors_is_not_repaired() -> None:
    item = a_content_item().in_state(S.VALIDATED).build()
    with pytest.raises(DomainError, match="only content with validation errors"):
        item.repaired(a_draft().for_product(item.product).build())


def test_rn09_more_than_one_repair_cannot_be_built_directly() -> None:
    item = _with_errors()
    with pytest.raises(ValidationError, match="RN-09"):
        ContentItem.model_validate({**item.model_dump(), "repairs": 2})


# --- RN-08: rejection needs a reason -----------------------------------------


@pytest.mark.parametrize("reason", [None, "", "não gostei"])
def test_rn08_rejection_without_a_reason_is_refused(reason: object) -> None:
    item = a_content_item().in_state(S.PENDING_REVIEW).build()
    with pytest.raises(DomainError, match="RN-08: a rejection needs a RejectionReason"):
        item.rejected(reason)  # type: ignore[arg-type]


def test_rn08_rejected_item_must_carry_its_reason() -> None:
    rejected = a_content_item().rejected_for(RejectionReason.OTHER).build()
    with pytest.raises(ValidationError, match="RN-08"):
        ContentItem.model_validate({**rejected.model_dump(), "rejection_reason": None})


# --- RN-07: only approved content is published, and only for real ------------


@pytest.mark.parametrize(
    "state", [S.GENERATED, S.VALIDATED, S.PENDING_REVIEW, S.REJECTED, S.PUBLISHED]
)
def test_rn07_not_approved_content_is_not_published(state: ContentState) -> None:
    item = _item_in(state)
    with pytest.raises(DomainError, match="RN-07: cannot publish"):
        item.published(_published_result(item))


@pytest.mark.parametrize("change", [{"dry_run": True}, {"success": False, "error": "timeout"}])
def test_rn07_dry_run_or_failed_write_does_not_publish(change: dict[str, object]) -> None:
    item = a_content_item().in_state(S.APPROVED).build()
    with pytest.raises(DomainError, match="dry run or a failed write"):
        item.published(_published_result(item, **change))


def test_rn07_result_of_another_item_is_refused() -> None:
    item = a_content_item().in_state(S.AUTO_APPROVED).build()
    with pytest.raises(DomainError, match="publication of OUTRO/site"):
        item.published(_published_result(item, sku="OUTRO"))


def test_rn07_publishable_text_per_state() -> None:
    for state in ContentState:
        item = _item_in(state)
        expected = {
            S.AUTO_APPROVED: item.draft,
            S.APPROVED: item.draft,
            S.EDITED: item.edited_draft,
        }.get(state)
        assert item.publishable == expected, state


# --- decision 3: an edit is revalidated by the deterministic policies --------


def test_edit_with_policy_errors_is_refused_and_nothing_changes() -> None:
    pending = a_content_item().in_state(S.PENDING_REVIEW).build()
    bad = a_draft().for_product(pending.product).with_extra_text("Garantia vitalícia.").build()
    with pytest.raises(InvalidEditError) as info:
        pending.edited(bad, policies_for(Channel.SITE))
    assert isinstance(info.value, DomainError)
    assert [f.rule for f in info.value.findings] == ["RN-04"]
    assert pending.state == S.PENDING_REVIEW
    assert pending.edited_draft is None


def test_rn04_edit_with_nbcal_promotion_is_refused() -> None:
    # T16: promotion in infantil_nbcal is an error, so a reviewer cannot add it either.
    bottle = (
        a_product()
        .named("Mamadeira Aurora 240 ml")
        .in_category("infantil_nbcal")
        .without_attributes()
        .with_attribute("material", "polipropileno")
        .with_attribute("capacity", 240, "ml")
        .build()
    )
    pending = a_content_item().for_product(bottle).in_state(S.PENDING_REVIEW).build()
    promo = a_draft().for_product(bottle).with_extra_text("Aproveite a oferta.").build()
    with pytest.raises(InvalidEditError) as info:
        pending.edited(promo, policies_for(Channel.SITE))
    assert [f.check for f in info.value.findings] == ["nbcal_promotion"]
    assert pending.state == S.PENDING_REVIEW


def test_edit_is_not_sent_to_the_fidelity_judge() -> None:
    # A claim without numbers or blocked terms is something only the model judge
    # would question (ADR 0006); in an edit the reviewer is the judge.
    pending = a_content_item().in_state(S.PENDING_REVIEW).build()
    claim = a_draft().for_product(pending.product).with_extra_text("Ideal para presente.").build()
    assert pending.edited(claim, policies_for(Channel.SITE)).state == S.EDITED


def test_edit_for_another_channel_or_product_is_refused() -> None:
    pending = a_content_item().in_state(S.PENDING_REVIEW).build()
    email = a_draft().for_product(pending.product).on_channel(Channel.EMAIL).build()
    with pytest.raises(DomainError, match="draft for email given to site content"):
        pending.edited(email, policies_for(Channel.EMAIL))
    other = a_draft().for_product(a_product().with_sku("OUTRO").build()).build()
    with pytest.raises(DomainError, match="draft for OUTRO given to product"):
        pending.edited(other, policies_for(Channel.SITE))


# --- creation and immutability ------------------------------------------------


def test_rn01_product_with_blocking_issues_does_not_get_content() -> None:
    product = a_product().with_blocking_issue("missing_attribute", field="brand").build()
    with pytest.raises(DomainError, match="RN-01"):
        ContentItem.generated(product, a_draft().for_product(product).build())


def test_report_of_another_draft_is_refused() -> None:
    item = a_content_item().build()
    other = a_draft().for_product(item.product).on_channel(Channel.EMAIL).build()
    report = policies_for(Channel.EMAIL).check(item.product, other)
    with pytest.raises(DomainError, match="report for CAN-001/email given to CAN-001/site"):
        item.validated(report)


def test_transitions_return_new_items_and_never_change_the_original() -> None:
    pending = a_content_item().in_state(S.PENDING_REVIEW).build()
    before = pending.model_dump()
    pending.approved()
    pending.rejected(RejectionReason.WRONG_TONE)
    pending.edited(a_draft().for_product(pending.product).build(), policies_for(Channel.SITE))
    assert pending.model_dump() == before


def test_item_is_frozen() -> None:
    item = a_content_item().build()
    with pytest.raises(ValidationError):
        item.state = S.PUBLISHED  # type: ignore[misc]


# --- review metadata (ADR 0005; added in T08) ---------------------------------

STAMP = ReviewStamp(
    reviewer="ana", decided_at=datetime(2026, 12, 6, 10, 0, tzinfo=UTC), review_seconds=42.5
)

REVIEW_TRANSITIONS: dict[str, Callable[[ContentItem], ContentItem]] = {
    "approved": lambda i: i.approved(stamp=STAMP),
    "edited": lambda i: i.edited(
        a_draft().for_product(i.product).build(), policies_for(i.channel), stamp=STAMP
    ),
    "rejected": lambda i: i.rejected(RejectionReason.WRONG_TONE, stamp=STAMP),
}


@pytest.mark.parametrize("name", list(REVIEW_TRANSITIONS))
def test_review_decision_records_reviewer_time_and_seconds(name: str) -> None:
    item = REVIEW_TRANSITIONS[name](a_content_item().in_state(S.PENDING_REVIEW).build())
    assert item.review == STAMP


def test_review_stamp_is_kept_after_publication() -> None:
    approved = a_content_item().in_state(S.PENDING_REVIEW).build().approved(stamp=STAMP)
    assert approved.published(_published_result(approved)).review == STAMP


def test_review_stamp_is_optional() -> None:
    assert a_content_item().in_state(S.APPROVED).build().review is None


@pytest.mark.parametrize("state", [S.GENERATED, S.VALIDATED, S.AUTO_APPROVED, S.PENDING_REVIEW])
def test_item_without_a_decision_cannot_carry_a_review_stamp(state: ContentState) -> None:
    item = _item_in(state)
    with pytest.raises(ValidationError, match="has no review decision yet"):
        ContentItem.model_validate({**item.model_dump(), "review": STAMP.model_dump()})


@pytest.mark.parametrize(
    "change",
    [
        {"reviewer": "  "},
        {"review_seconds": -1.0},
        {"decided_at": datetime(2026, 12, 6, 10, 0)},
    ],
    ids=["blank-reviewer", "negative-seconds", "naive-time"],
)
def test_review_stamp_refuses_incoherent_values(change: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ReviewStamp.model_validate({**STAMP.model_dump(), **change})
