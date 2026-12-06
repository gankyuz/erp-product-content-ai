"""PolicySet: fluent, immutable composition of the deterministic policies (ADR 0009, 7.3)."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.shared import Channel, DomainError
from tests.builders import a_draft, a_product


def test_each_policy_adds_its_rule(channels: ChannelRules, blocked: BlockedTerms) -> None:
    mug = a_product().build()
    draft = (
        a_draft()
        .for_product(mug)
        .on_channel(Channel.SITE)
        .with_extra_text("O melhor do mercado, aguenta 90 graus.")
        .build()
    )
    base = PolicySet.for_channel(Channel.SITE, channels)
    assert base.with_lengths().check(mug, draft).findings == []
    assert {f.rule for f in base.with_number_fidelity().check(mug, draft).findings} == {"RN-02"}
    assert {f.rule for f in base.with_blocked_terms(blocked).check(mug, draft).findings} == {
        "RN-04"
    }
    full = base.with_lengths().with_blocked_terms(blocked).with_number_fidelity()
    assert full.names == ("lengths", "blocked_terms", "numbers_in_source")
    assert {f.rule for f in full.check(mug, draft).findings} == {"RN-02", "RN-04"}


def test_calls_do_not_change_the_original(channels: ChannelRules, blocked: BlockedTerms) -> None:
    base = PolicySet.for_channel(Channel.SITE, channels)
    base.with_lengths().with_blocked_terms(blocked)
    assert base.names == ()
    lengths = base.with_lengths()
    lengths.with_number_fidelity()
    assert lengths.names == ("lengths",)


def test_empty_set_fails_on_check(channels: ChannelRules) -> None:
    mug = a_product().build()
    draft = a_draft().for_product(mug).on_channel(Channel.SITE).build()
    with pytest.raises(DomainError, match=r"empty PolicySet.*with_lengths\(\)"):
        PolicySet.for_channel(Channel.SITE, channels).check(mug, draft)


def test_draft_of_another_channel_is_refused(channels: ChannelRules) -> None:
    mug = a_product().build()
    draft = a_draft().for_product(mug).on_channel(Channel.EMAIL).build()
    policies = PolicySet.for_channel(Channel.SITE, channels).with_lengths()
    with pytest.raises(DomainError, match="'email' checked with the 'site' policies"):
        policies.check(mug, draft)


def test_same_policy_twice_fails_early(channels: ChannelRules) -> None:
    with pytest.raises(DomainError, match="'lengths' is already in the set"):
        PolicySet.for_channel(Channel.SITE, channels).with_lengths().with_lengths()


def test_channel_without_rules_fails_early(channels: ChannelRules) -> None:
    only_site = channels.model_copy(
        update={"channels": {Channel.SITE: channels.channels[Channel.SITE]}}
    )
    with pytest.raises(DomainError, match="no channel rules for 'email'"):
        PolicySet.for_channel(Channel.EMAIL, only_site)


# --- T06: new policies and the standard set per channel ------------------------------


def test_standard_set_has_every_policy_and_title_format_only_on_marketplace(
    channels: ChannelRules, blocked: BlockedTerms
) -> None:
    common = (
        "blocked_terms",
        "numbers_in_source",
        "materials_in_source",
        "cited_attributes",
        "nbcal",
    )
    marketplace = PolicySet.standard_for(Channel.MARKETPLACE, channels, blocked)
    assert marketplace.names == ("lengths", "title_format", *common)
    for channel in (Channel.SITE, Channel.EMAIL):
        assert PolicySet.standard_for(channel, channels, blocked).names == ("lengths", *common)


def test_standard_set_passes_a_clean_draft(channels: ChannelRules, blocked: BlockedTerms) -> None:
    mug = a_product().build()
    for channel in Channel:
        draft = a_draft().for_product(mug).on_channel(channel).build()
        report = PolicySet.standard_for(channel, channels, blocked).check(mug, draft)
        assert report.findings == [], (channel, report.findings)


def test_new_policies_add_their_findings(channels: ChannelRules) -> None:
    mug = a_product().build()
    draft = (
        a_draft()
        .for_product(mug)
        .on_channel(Channel.MARKETPLACE)
        .with_extra_text("Feita de porcelana.")
        .build()
    )
    draft = draft.model_copy(
        update={"title": "Caneca!", "cited_attributes": [*draft.cited_attributes, "cor_extra"]}
    )
    base = PolicySet.for_channel(Channel.MARKETPLACE, channels)
    checks = {
        "materials_in_source": base.with_material_fidelity(),
        "cited_attributes": base.with_cited_attributes(),
        "title_format": base.with_title_format(),
    }
    for check, policies in checks.items():
        assert [f.check for f in policies.check(mug, draft).findings] == [check]


def test_new_methods_do_not_change_the_original(channels: ChannelRules) -> None:
    base = PolicySet.for_channel(Channel.MARKETPLACE, channels)
    base.with_material_fidelity().with_cited_attributes().with_title_format().with_nbcal()
    assert base.names == ()


def test_title_format_on_a_channel_without_one_fails_early(channels: ChannelRules) -> None:
    with pytest.raises(DomainError, match="'site' has no title_format"):
        PolicySet.for_channel(Channel.SITE, channels).with_title_format()
