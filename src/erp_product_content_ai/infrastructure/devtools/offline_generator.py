"""A ``ContentGenerator`` that never calls a model: the text repeats the product data.

For development only (``erp-content review demo-queue``) and as the single
source of the "clean draft" used by the test builders (``a_draft()``) and the
``FakeGenerator`` of tests/fakes/. Production code must not import tests, so
the text recipe lives here and the tests reuse it.

The draft uses only the product's own name and attributes, so every
deterministic policy passes unless the caller appends ``extra_text`` (e.g. a
blocked term, to show a finding in the review queue).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import (
    ChannelLimits,
    ChannelRules,
    ContentDraft,
    ValidationFinding,
)
from erp_product_content_ai.domain.shared import Channel

OFFLINE_MODEL = "offline"
OFFLINE_PROMPT_VERSION = "offline-v1"


def draft_from_attributes(
    product: Product,
    channel: Channel,
    *,
    extra_text: str = "",
    model: str = OFFLINE_MODEL,
    prompt_version: str = OFFLINE_PROMPT_VERSION,
    generated_at: datetime,
) -> ContentDraft:
    """A draft whose every field comes from the product; ``extra_text`` ends the long text."""
    facts = ", ".join(f"{a.key}: {a.as_text()}" for a in product.attributes)
    long = f"{product.name}. {facts}. {extra_text}".strip()
    return ContentDraft(
        sku=product.sku,
        channel=channel,
        title=product.name,
        short_description=product.name,
        long_description=long,
        bullets=[f"{a.key}: {a.as_text()}" for a in product.attributes],
        meta_title=product.name[:60],
        meta_description=(long * 3)[:150],
        cited_attributes=[a.key for a in product.attributes],
        model=model,
        prompt_version=prompt_version,
        generated_at=generated_at,
    )


class OfflineGenerator:
    """``ContentGenerator`` port without a model. ``repair()`` drops the extra text.

    With ``channel_rules``, the draft is cut to the channel's limits (title,
    descriptions, number of bullets), as a real generator is asked to do, so
    the findings left are the interesting ones.
    """

    def __init__(self, channel_rules: ChannelRules | None = None, extra_text: str = "") -> None:
        self.channel_rules = channel_rules
        self.extra_text = extra_text

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        return self._fit(
            draft_from_attributes(
                product, channel, extra_text=self.extra_text, generated_at=datetime.now(UTC)
            )
        )

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        return self._fit(draft_from_attributes(product, channel, generated_at=datetime.now(UTC)))

    def _fit(self, draft: ContentDraft) -> ContentDraft:
        if self.channel_rules is None or draft.channel not in self.channel_rules.channels:
            return draft
        limits: ChannelLimits = self.channel_rules.channels[draft.channel]
        return draft.model_copy(
            update={
                "title": _cut(draft.title, limits.title_max),
                "short_description": _cut(draft.short_description, limits.short_description_max),
                "long_description": _cut(draft.long_description, limits.long_description_max),
                "bullets": draft.bullets[: limits.bullets_max],
            }
        )


def _cut(text: str, limit: int) -> str:
    """At most ``limit`` characters, cut at a word boundary."""
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:")
