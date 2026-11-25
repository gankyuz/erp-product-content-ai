from __future__ import annotations

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.domain import Channel, NormalizedProduct
from erp_product_content_ai.generation import FakeGenerator
from erp_product_content_ai.validation import (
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


# --- RN-03: meta tags are generation targets, not limits (R03, decision 2026-11-25)


def _meta_findings(channels: ChannelsConfig, mug: NormalizedProduct, **update: str) -> list[str]:
    content = FakeGenerator().generate(mug, Channel.SITE).model_copy(update=update)
    return [f.field or "" for f in check_lengths(channels)(mug, content)]


def test_rn03_long_meta_description_is_not_an_error(
    mug: NormalizedProduct, channels: ChannelsConfig
) -> None:
    long_meta = " ".join(["caneca"] * 35)  # ~240 chars: above the 155 target, below hard max
    assert _meta_findings(channels, mug, meta_description=long_meta) == []


def test_rn03_empty_meta_is_an_error(mug: NormalizedProduct, channels: ChannelsConfig) -> None:
    fields = _meta_findings(channels, mug, meta_title=" ", meta_description="")
    assert fields == ["meta_title", "meta_description"]


def test_rn03_degenerate_meta_description_is_an_error(
    mug: NormalizedProduct, channels: ChannelsConfig
) -> None:
    assert _meta_findings(channels, mug, meta_description="Caneca azul") == ["meta_description"]


def test_rn03_meta_above_technical_hard_max_is_an_error(
    mug: NormalizedProduct, channels: ChannelsConfig
) -> None:
    assert _meta_findings(channels, mug, meta_title="x" * 301) == ["meta_title"]


def test_rn03_marketplace_and_email_have_no_meta_checks(
    mug: NormalizedProduct, channels: ChannelsConfig
) -> None:
    for channel in (Channel.MARKETPLACE, Channel.EMAIL):
        content = FakeGenerator().generate(mug, channel)
        content = content.model_copy(
            update={"title": "Caneca", "meta_title": "", "meta_description": ""}
        )
        assert check_lengths(channels)(mug, content) == []


def test_rn04_weight_loss_variant_is_caught_for_supplements(
    mug: NormalizedProduct, blocked: BlockedTermsConfig
) -> None:
    supplement = mug.model_copy(update={"category": "suplementos"})
    content = FakeGenerator(extra_text="Ajuda no emagrecimento.").generate(supplement, Channel.SITE)
    assert [f.evidence for f in check_blocked_terms(blocked)(supplement, content)] == [
        "emagrecimento"
    ]
