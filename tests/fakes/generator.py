"""Deterministic generator for tests and offline evaluation. Never calls a model."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft, ValidationFinding
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.groq import PROMPT_VERSION
from tests.builders import a_draft


class FakeGenerator:
    """Uses only the product's own attributes (same text as ``a_draft()``).

    ``extra_text`` lets tests inject content (e.g. an invented fact) in the first
    draft; ``repaired_text`` is what ``repair()`` adds instead (default: nothing,
    so the repair removes the invented fact). Every repair request is recorded.
    """

    def __init__(self, extra_text: str = "", repaired_text: str = "") -> None:
        self.extra_text = extra_text
        self.repaired_text = repaired_text
        self.repairs: list[tuple[str, Channel, list[ValidationFinding]]] = []

    def _draft(self, product: Product, channel: Channel, text: str) -> ContentDraft:
        return (
            a_draft()
            .for_product(product)
            .on_channel(channel)
            .with_extra_text(text)
            .generated_by("fake", PROMPT_VERSION)
            .generated_at_time(datetime.now(UTC))
            .build()
        )

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        return self._draft(product, channel, self.extra_text)

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        self.repairs.append((product.sku, channel, list(errors)))
        return self._draft(product, channel, self.repaired_text)
