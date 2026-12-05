from __future__ import annotations

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.domain import (
    Channel,
    NormalizedProduct,
    ReviewDecision,
    ReviewRecord,
)
from erp_product_content_ai.generation import FakeGenerator
from erp_product_content_ai.review import route
from erp_product_content_ai.validation import default_checks, validate
from tests.builders import a_product


def _route(
    p: NormalizedProduct, ch: ChannelsConfig, bl: BlockedTermsConfig, extra: str = ""
) -> ReviewRecord:
    content = FakeGenerator(extra_text=extra).generate(p, Channel.SITE)
    report = validate(p, content, default_checks(ch, bl))
    return route(p, content, report, ch.review)


def test_rn06_clean_cheap_non_sensitive_is_auto_approved(
    channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(a_product().build(), channels, blocked)
    assert rec.decision == ReviewDecision.AUTO_APPROVED
    assert rec.routing_reasons == []


def test_rn05_validation_error_goes_to_queue(
    channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(a_product().build(), channels, blocked, extra="Aguenta 90 graus.")
    assert rec.decision == ReviewDecision.PENDING


def test_rn05_sensitive_category_goes_to_queue(
    channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(a_product().in_category("infantil").build(), channels, blocked)
    assert rec.decision == ReviewDecision.PENDING


def test_rn05_expensive_product_goes_to_queue(
    channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    rec = _route(a_product().priced_at(999.0).build(), channels, blocked)
    assert rec.decision == ReviewDecision.PENDING
