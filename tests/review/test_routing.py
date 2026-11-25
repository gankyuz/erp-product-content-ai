from __future__ import annotations

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.domain import Channel, NormalizedProduct, ReviewDecision
from erp_product_content_ai.generation import FakeGenerator
from erp_product_content_ai.review import route
from erp_product_content_ai.validation import default_checks, validate


def _route(p: NormalizedProduct, ch: ChannelsConfig, bl: BlockedTermsConfig, extra: str = ""):
    content = FakeGenerator(extra_text=extra).generate(p, Channel.SITE)
    report = validate(p, content, default_checks(ch, bl))
    return route(p, content, report, ch.review)


def test_rn06_clean_cheap_non_sensitive_is_auto_approved(
    mug: NormalizedProduct, channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(mug, channels, blocked)
    assert rec.decision == ReviewDecision.AUTO_APPROVED
    assert rec.routing_reasons == []


def test_rn05_validation_error_goes_to_queue(
    mug: NormalizedProduct, channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(mug, channels, blocked, extra="Aguenta 90 graus.")
    assert rec.decision == ReviewDecision.PENDING


def test_rn05_sensitive_category_goes_to_queue(
    mug: NormalizedProduct, channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(mug.model_copy(update={"category": "infantil"}), channels, blocked)
    assert rec.decision == ReviewDecision.PENDING


def test_rn05_expensive_product_goes_to_queue(
    mug: NormalizedProduct, channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(mug.model_copy(update={"price": 999.0}), channels, blocked)
    assert rec.decision == ReviewDecision.PENDING
