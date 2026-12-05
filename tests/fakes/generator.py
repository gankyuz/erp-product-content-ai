"""Deterministic generator for tests and offline evaluation. Never calls a model."""

from __future__ import annotations

from datetime import UTC, datetime

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.groq import PROMPT_VERSION
from tests.builders import a_draft


class FakeGenerator:
    """Uses only the product's own attributes (same text as ``a_draft()``)."""

    def __init__(self, extra_text: str = "") -> None:
        # extra_text lets tests inject content (e.g. an invented fact).
        self.extra_text = extra_text

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        return (
            a_draft()
            .for_product(product)
            .on_channel(channel)
            .with_extra_text(self.extra_text)
            .generated_by("fake", PROMPT_VERSION)
            .generated_at_time(datetime.now(UTC))
            .build()
        )
