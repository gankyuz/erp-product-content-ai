from __future__ import annotations

from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules
from erp_product_content_ai.domain.content.policies import (
    PolicySet,
    check_blocked_terms,
    check_lengths,
    check_numbers_in_source,
)
from erp_product_content_ai.domain.shared import Channel
from tests.builders import a_draft, a_product


def test_clean_content_passes(channels: ChannelRules, blocked: BlockedTerms) -> None:
    mug = a_product().build()
    content = a_draft().for_product(mug).on_channel(Channel.SITE).build()
    policies = (
        PolicySet.for_channel(Channel.SITE, channels)
        .with_lengths()
        .with_blocked_terms(blocked)
        .with_number_fidelity()
    )
    report = policies.check(mug, content)
    assert report.passed, report.findings


def test_rn02_invented_number_is_error() -> None:
    mug = a_product().build()
    content = (
        a_draft()
        .for_product(mug)
        .on_channel(Channel.SITE)
        .with_extra_text("Suporta até 90 graus.")
        .build()
    )
    findings = check_numbers_in_source(mug, content)
    assert [f.evidence for f in findings] == ["90"]
    assert findings[0].rule == "RN-02"


def test_rn02_number_from_source_is_accepted() -> None:
    mug = a_product().with_attribute("capacidade", 350, "ml").build()
    content = (
        a_draft()
        .for_product(mug)
        .on_channel(Channel.SITE)
        .with_extra_text("São 350 ml de capacidade.")
        .build()
    )
    assert check_numbers_in_source(mug, content) == []


def test_rn03_title_too_long_for_marketplace(channels: ChannelRules) -> None:
    mug = a_product().build()
    content = a_draft().for_product(mug).on_channel(Channel.MARKETPLACE).build()
    content = content.model_copy(update={"title": "x" * 61})
    findings = check_lengths(channels)(mug, content)
    assert any(f.field == "title" and f.rule == "RN-03" for f in findings)


def test_rn04_blocked_term_any_category(blocked: BlockedTerms) -> None:
    mug = a_product().build()
    content = (
        a_draft()
        .for_product(mug)
        .on_channel(Channel.SITE)
        .with_extra_text("É o melhor do mercado.")
        .build()
    )
    findings = check_blocked_terms(blocked)(mug, content)
    assert [f.evidence for f in findings] == ["o melhor do mercado"]


def test_rn04_category_scoped_term_only_applies_to_its_category(
    blocked: BlockedTerms,
) -> None:
    mug = a_product().build()
    content = (
        a_draft()
        .for_product(mug)
        .on_channel(Channel.SITE)
        .with_extra_text("Tecnologia anti-idade.")
        .build()
    )
    assert check_blocked_terms(blocked)(mug, content) == []

    cosmetic = a_product().in_category("cosmeticos").build()
    assert check_blocked_terms(blocked)(cosmetic, content) != []


# --- RN-03: meta tags are generation targets, not limits (R03, decision 2026-11-25)


def _meta_findings(channels: ChannelRules, **update: str) -> list[str]:
    mug = a_product().build()
    content = a_draft().for_product(mug).on_channel(Channel.SITE).build().model_copy(update=update)
    return [f.field or "" for f in check_lengths(channels)(mug, content)]


def test_rn03_long_meta_description_is_not_an_error(channels: ChannelRules) -> None:
    long_meta = " ".join(["caneca"] * 35)  # ~240 chars: above the 155 target, below hard max
    assert _meta_findings(channels, meta_description=long_meta) == []


def test_rn03_empty_meta_is_an_error(channels: ChannelRules) -> None:
    fields = _meta_findings(channels, meta_title=" ", meta_description="")
    assert fields == ["meta_title", "meta_description"]


def test_rn03_degenerate_meta_description_is_an_error(channels: ChannelRules) -> None:
    assert _meta_findings(channels, meta_description="Caneca azul") == ["meta_description"]


def test_rn03_meta_above_technical_hard_max_is_an_error(channels: ChannelRules) -> None:
    assert _meta_findings(channels, meta_title="x" * 301) == ["meta_title"]


def test_rn03_marketplace_and_email_have_no_meta_checks(channels: ChannelRules) -> None:
    mug = a_product().build()
    for channel in (Channel.MARKETPLACE, Channel.EMAIL):
        content = a_draft().for_product(mug).on_channel(channel).build()
        content = content.model_copy(
            update={"title": "Caneca", "meta_title": "", "meta_description": ""}
        )
        assert check_lengths(channels)(mug, content) == []


def test_rn04_weight_loss_variant_is_caught_for_supplements(blocked: BlockedTerms) -> None:
    supplement = a_product().in_category("suplementos").build()
    content = (
        a_draft()
        .for_product(supplement)
        .on_channel(Channel.SITE)
        .with_extra_text("Ajuda no emagrecimento.")
        .build()
    )
    assert [f.evidence for f in check_blocked_terms(blocked)(supplement, content)] == [
        "emagrecimento"
    ]
