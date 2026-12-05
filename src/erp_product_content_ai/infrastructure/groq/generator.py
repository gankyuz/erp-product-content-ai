"""Real generator on Groq (open-weight models, ADR 0002).  Task: T05."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft, ValidationFinding
from erp_product_content_ai.domain.shared import Channel

PROMPT_VERSION = "v0"

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings


class GroqContentGenerator:
    """Calls the model through Groq's OpenAI-compatible API.

    Requirements:
    - only validated attributes + brand style + approved examples in the prompt;
    - structured output parsed into ContentDraft (no free text);
    - low temperature; record model, prompt_version and token usage;
    - `repair()` receives the validation errors (ADR 0006, RN-09).
    """

    def __init__(self, model: str) -> None:
        self.model = model

    @classmethod
    def from_settings(cls, settings: Settings) -> GroqContentGenerator:
        return cls(settings.require_llm_model())

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        raise NotImplementedError("T05")

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        raise NotImplementedError("T05")
