"""Builder for content drafts."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Self

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft
from erp_product_content_ai.domain.shared import Channel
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
