"""Generation interface. Stage 3.

Every generator implements ContentGenerator, so tests and evals can swap
the real model for FakeGenerator (tests/fakes). ADR 0006 adds `repair()` (task T05).
"""

from __future__ import annotations

from typing import Protocol

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft
from erp_product_content_ai.domain.shared import Channel


class ContentGenerator(Protocol):
    def generate(self, product: Product, channel: Channel) -> ContentDraft: ...
