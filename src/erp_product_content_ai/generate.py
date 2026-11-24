"""Stage 3 — generate channel content.  Task: T05.

Generation is behind the ContentGenerator protocol so tests and evals can
swap the real LLM for FakeGenerator.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol

from erp_product_content_ai.contracts import Channel, GeneratedContent, NormalizedProduct

PROMPT_VERSION = "v0"


class ContentGenerator(Protocol):
    def generate(self, product: NormalizedProduct, channel: Channel) -> GeneratedContent: ...


class LLMGenerator:
    """Real generator. Provider/model chosen in ADR 0002.

    Requirements:
    - only validated attributes + brand style + approved examples in the prompt;
    - structured output parsed into GeneratedContent (no free text);
    - low temperature; record model, prompt_version and token usage.
    """

    def __init__(self, model: str) -> None:
        self.model = model

    def generate(self, product: NormalizedProduct, channel: Channel) -> GeneratedContent:
        raise NotImplementedError("T05")


class FakeGenerator:
    """Deterministic generator for tests. Uses only the product's own attributes."""

    def __init__(self, extra_text: str = "") -> None:
        # extra_text lets tests inject content (e.g. an invented fact).
        self.extra_text = extra_text

    def generate(self, product: NormalizedProduct, channel: Channel) -> GeneratedContent:
        facts = ", ".join(f"{a.key}: {a.as_text()}" for a in product.attributes)
        long = f"{product.name}. {facts}. {self.extra_text}".strip()
        return GeneratedContent(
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
