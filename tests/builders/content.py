"""Builders for content drafts and content items."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import cache
from typing import Self

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ContentDraft,
    ContentItem,
    ContentState,
    RejectionReason,
    ReviewPolicy,
)
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules
from tests.builders.products import a_product

FIXED_TIME = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)

_TEXT_FIELDS = frozenset(
    {"title", "short_description", "long_description", "meta_title", "meta_description"}
)


@dataclass(frozen=True)
class DraftBuilder:
    """A ``ContentDraft`` that uses only the product's own attributes.

    Defaults: the default product (``a_product()``) on the ``site`` channel; the
    text is clean, so every deterministic policy passes. ``with_extra_text``
    appends a sentence (e.g. an invented fact) to the long description.
    """

    product: Product | None = None
    channel: Channel = Channel.SITE
    extra_text: str = ""
    overrides: tuple[tuple[str, str], ...] = ()
    model: str = "fake"
    prompt_version: str = "v0"
    generated_at: datetime = FIXED_TIME

    def for_product(self, product: Product) -> Self:
        return replace(self, product=product)

    def on_channel(self, channel: Channel) -> Self:
        return replace(self, channel=channel)

    def with_extra_text(self, text: str) -> Self:
        return replace(self, extra_text=text)

    def with_text(self, field: str, text: str) -> Self:
        """Replace one text field (``title``, ``meta_description``...)."""
        if field not in _TEXT_FIELDS:
            raise ValueError(
                f"with_text({field!r}): not a text field; use one of {sorted(_TEXT_FIELDS)}"
            )
        return replace(self, overrides=(*self.overrides, (field, text)))

    def generated_by(self, model: str, prompt_version: str) -> Self:
        return replace(self, model=model, prompt_version=prompt_version)

    def generated_at_time(self, when: datetime) -> Self:
        return replace(self, generated_at=when)

    def build(self) -> ContentDraft:
        product = self.product or a_product().build()
        facts = ", ".join(f"{a.key}: {a.as_text()}" for a in product.attributes)
        long = f"{product.name}. {facts}. {self.extra_text}".strip()
        draft = ContentDraft(
            sku=product.sku,
            channel=self.channel,
            title=product.name,
            short_description=product.name,
            long_description=long,
            bullets=[f"{a.key}: {a.as_text()}" for a in product.attributes],
            meta_title=product.name[:60],
            meta_description=(long * 3)[:150],
            cited_attributes=[a.key for a in product.attributes],
            model=self.model,
            prompt_version=self.prompt_version,
            generated_at=self.generated_at,
        )
        return draft.model_copy(update=dict(self.overrides)) if self.overrides else draft


def a_draft() -> DraftBuilder:
    return DraftBuilder()


_NEEDS_REVIEW = frozenset(
    {
        ContentState.PENDING_REVIEW,
        ContentState.APPROVED,
        ContentState.EDITED,
        ContentState.REJECTED,
    }
)


@cache
def _rules() -> tuple[ChannelRules, BlockedTerms]:
    return load_channel_rules(), load_blocked_terms()


def policies_for(channel: Channel) -> PolicySet:
    """The deterministic policies with the real rules of config/."""
    channel_rules, blocked_terms = _rules()
    return (
        PolicySet.for_channel(channel, channel_rules)
        .with_lengths()
        .with_blocked_terms(blocked_terms)
        .with_number_fidelity()
    )


def review_policy() -> ReviewPolicy:
    return _rules()[0].review


@dataclass(frozen=True)
class ContentItemBuilder:
    """A ``ContentItem`` taken to ``state`` through the real transitions and rules.

    Without a product, the default mug is used; for states after the review
    queue it is priced above the review threshold (RN-05) so that routing sends
    it to a human. ``build()`` fails, saying why, if the routing of the given
    product cannot reach the requested state.
    """

    product: Product | None = None
    channel: Channel = Channel.SITE
    extra_text: str = ""
    state: ContentState = ContentState.GENERATED
    reason: RejectionReason = RejectionReason.WRONG_TONE

    def for_product(self, product: Product) -> Self:
        return replace(self, product=product)

    def on_channel(self, channel: Channel) -> Self:
        return replace(self, channel=channel)

    def with_extra_text(self, text: str) -> Self:
        return replace(self, extra_text=text)

    def in_state(self, state: ContentState) -> Self:
        return replace(self, state=state)

    def rejected_for(self, reason: RejectionReason) -> Self:
        return replace(self, state=ContentState.REJECTED, reason=reason)

    def build(self) -> ContentItem:
        product = self.product or (
            a_product().priced_at(999.0).build()
            if self.state in _NEEDS_REVIEW
            else a_product().build()
        )
        draft = (
            a_draft()
            .for_product(product)
            .on_channel(self.channel)
            .with_extra_text(self.extra_text)
            .build()
        )
        item = ContentItem.generated(product, draft)
        if self.state == ContentState.GENERATED:
            return item
        item = item.validated(policies_for(self.channel).check(product, draft))
        if self.state == ContentState.VALIDATED:
            return item
        item = item.routed(review_policy())
        wanted = (
            ContentState.PENDING_REVIEW
            if self.state in _NEEDS_REVIEW
            else ContentState.AUTO_APPROVED
        )
        if item.state != wanted:
            raise ValueError(
                f"in_state({self.state.value}) needs routing to {wanted.value}, but the "
                f"product was routed to {item.state.value} ({list(item.routing_reasons)}); "
                "pass another product with for_product()"
            )
        if self.state == ContentState.APPROVED:
            return item.approved()
        if self.state == ContentState.EDITED:
            edit = a_draft().for_product(product).on_channel(self.channel).build()
            return item.edited(edit, policies_for(self.channel))
        if self.state == ContentState.REJECTED:
            return item.rejected(self.reason)
        if self.state == ContentState.PUBLISHED:
            result = PublishResult(
                sku=product.sku, channel=self.channel, dry_run=False, success=True
            )
            return item.published(result)
        return item


def a_content_item() -> ContentItemBuilder:
    return ContentItemBuilder()
