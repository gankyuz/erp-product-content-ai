from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ReviewDecision,
    RoutingReason,
    RoutingReasonCode,
)
from erp_product_content_ai.domain.content.policies import PolicySet, route
from erp_product_content_ai.domain.content.policies.routing import Routing
from erp_product_content_ai.domain.shared import Channel
from tests.builders import a_draft, a_product


def _route(p: Product, ch: ChannelRules, bl: BlockedTerms, extra: str = "") -> Routing:
    content = a_draft().for_product(p).on_channel(Channel.SITE).with_extra_text(extra).build()
    policies = PolicySet.for_channel(Channel.SITE, ch).with_lengths().with_blocked_terms(bl)
    report = policies.with_number_fidelity().check(p, content)
    return route(p, report, ch.review)


def test_rn06_clean_cheap_non_sensitive_is_auto_approved(
    channels: ChannelRules, blocked: BlockedTerms
) -> None:
    rec = _route(a_product().build(), channels, blocked)
    assert rec.decision == ReviewDecision.AUTO_APPROVED
    assert rec.reasons == ()


def test_rn05_validation_error_goes_to_queue(channels: ChannelRules, blocked: BlockedTerms) -> None:
    rec = _route(a_product().build(), channels, blocked, extra="Aguenta 90 graus.")
    assert rec.decision == ReviewDecision.PENDING
    assert rec.reasons == (
        RoutingReason(code=RoutingReasonCode.VALIDATION_ERRORS, params={"count": 1}),
    )


def test_rn05_sensitive_category_goes_to_queue(
    channels: ChannelRules, blocked: BlockedTerms
) -> None:
    rec = _route(a_product().in_category("infantil").build(), channels, blocked)
    assert rec.decision == ReviewDecision.PENDING
    assert rec.reasons == (
        RoutingReason(code=RoutingReasonCode.SENSITIVE_CATEGORY, params={"category": "infantil"}),
    )


def test_rn05_expensive_product_goes_to_queue(
    channels: ChannelRules, blocked: BlockedTerms
) -> None:
    rec = _route(a_product().priced_at(999.0).build(), channels, blocked)
    assert rec.decision == ReviewDecision.PENDING
    assert rec.reasons == (
        RoutingReason(
            code=RoutingReasonCode.PRICE_THRESHOLD,
            params={"price": 999.0, "threshold": channels.review.price_threshold},
        ),
    )
    assert rec.reasons[0].message == f"price >= {channels.review.price_threshold}"
