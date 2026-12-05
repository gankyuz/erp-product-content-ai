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
