"""The draft builder: clean defaults, immutability, early failure."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.content import ContentState, RejectionReason
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules
from tests.builders import a_content_item, a_draft, a_product


@pytest.mark.parametrize("channel", list(Channel))
def test_default_draft_passes_every_deterministic_policy(channel: Channel) -> None:
    policies = (
        PolicySet.for_channel(channel, load_channel_rules())
        .with_lengths()
        .with_blocked_terms(load_blocked_terms())
        .with_number_fidelity()
    )
    assert policies.check(a_product().build(), a_draft().on_channel(channel).build()).passed


def test_draft_calls_do_not_change_the_original() -> None:
    base = a_draft()
    before = base.build()
    base.on_channel(Channel.EMAIL).with_extra_text("90 graus").with_text("title", "x")
    base.for_product(a_product().with_sku("OUTRO").build()).generated_by("m", "v9")
    assert base.build() == before


def test_draft_follows_its_product() -> None:
    product = a_product().with_sku("XYZ-9").named("Garrafa").build()
    draft = a_draft().for_product(product).with_extra_text("Extra.").build()
    assert (draft.sku, draft.title) == ("XYZ-9", "Garrafa")
    assert draft.long_description.endswith("Extra.")


def test_unknown_text_field_fails_early() -> None:
    with pytest.raises(ValueError, match=r"with_text\('price'\): not a text field"):
        a_draft().with_text("price", "10")


@pytest.mark.parametrize("state", list(ContentState))
def test_content_item_reaches_every_state_through_the_transitions(state: ContentState) -> None:
    assert a_content_item().in_state(state).build().state == state


def test_content_item_calls_do_not_change_the_original() -> None:
    base = a_content_item()
    before = base.build()
    base.in_state(ContentState.PUBLISHED).on_channel(Channel.EMAIL).with_extra_text("x")
    base.rejected_for(RejectionReason.OTHER).for_product(a_product().with_sku("Y").build())
    assert base.build() == before


def test_content_item_fails_on_build_when_routing_cannot_reach_the_state() -> None:
    builder = a_content_item().for_product(a_product().build()).in_state(ContentState.APPROVED)
    with pytest.raises(ValueError, match=r"needs routing to pending_review.*for_product\(\)"):
        builder.build()
