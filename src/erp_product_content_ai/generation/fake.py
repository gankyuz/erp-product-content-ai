"""Deterministic generator for tests and offline evaluation. Never calls a model."""

from __future__ import annotations

from datetime import UTC, datetime

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.generation.base import PROMPT_VERSION


class FakeGenerator:
    """Uses only the product's own attributes."""

    def __init__(self, extra_text: str = "") -> None:
        # extra_text lets tests inject content (e.g. an invented fact).
        self.extra_text = extra_text

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        facts = ", ".join(f"{a.key}: {a.as_text()}" for a in product.attributes)
        long = f"{product.name}. {facts}. {self.extra_text}".strip()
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
            model="fake",
            prompt_version=PROMPT_VERSION,
            generated_at=datetime.now(UTC),
        )
