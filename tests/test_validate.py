from __future__ import annotations

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.contracts import Channel, NormalizedProduct
from erp_product_content_ai.generate import FakeGenerator
from erp_product_content_ai.validate import (
    check_blocked_terms,
    check_lengths,
    check_numbers_in_source,
    default_checks,
    validate,
)


def test_clean_content_passes(
    mug: NormalizedProduct, channels: ChannelsConfig, blocked: BlockedTermsConfig
) -> None:
    content = FakeGenerator().generate(mug, Channel.SITE)
    report = validate(mug, content, default_checks(channels, blocked))
    assert report.passed, report.findings


def test_rn02_invented_number_is_error(mug: NormalizedProduct) -> None:
    content = FakeGenerator(extra_text="Suporta até 90 graus.").generate(mug, Channel.SITE)
    findings = check_numbers_in_source(mug, content)
    assert [f.evidence for f in findings] == ["90"]
    assert findings[0].rule == "RN-02"


def test_rn02_number_from_source_is_accepted(mug: NormalizedProduct) -> None:
    content = FakeGenerator(extra_text="São 350 ml de capacidade.").generate(mug, Channel.SITE)
    assert check_numbers_in_source(mug, content) == []


def test_rn03_title_too_long_for_marketplace(
    mug: NormalizedProduct, channels: ChannelsConfig
) -> None:
    content = FakeGenerator().generate(mug, Channel.MARKETPLACE)
    content = content.model_copy(update={"title": "x" * 61})
    findings = check_lengths(channels)(mug, content)
    assert any(f.field == "title" and f.rule == "RN-03" for f in findings)


def test_rn04_blocked_term_any_category(
    mug: NormalizedProduct, blocked: BlockedTermsConfig
) -> None:
    content = FakeGenerator(extra_text="É o melhor do mercado.").generate(mug, Channel.SITE)
    findings = check_blocked_terms(blocked)(mug, content)
    assert [f.evidence for f in findings] == ["o melhor do mercado"]


def test_rn04_category_scoped_term_only_applies_to_its_category(
    mug: NormalizedProduct, blocked: BlockedTermsConfig
) -> None:
    content = FakeGenerator(extra_text="Tecnologia anti-idade.").generate(mug, Channel.SITE)
    assert check_blocked_terms(blocked)(mug, content) == []

    cosmetic = mug.model_copy(update={"category": "cosmeticos"})
    assert check_blocked_terms(blocked)(cosmetic, content) != []
