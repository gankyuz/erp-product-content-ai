"""Real generator on Groq (open-weight models, ADR 0002).  Task: T05."""

from __future__ import annotations

from erp_product_content_ai.domain import Channel, GeneratedContent, NormalizedProduct


class LLMGenerator:
    """Calls the model through Groq's OpenAI-compatible API.

    Requirements:
    - only validated attributes + brand style + approved examples in the prompt;
    - structured output parsed into GeneratedContent (no free text);
    - low temperature; record model, prompt_version and token usage;
    - `repair()` receives the validation errors (ADR 0006, RN-09).
    """

    def __init__(self, model: str) -> None:
        self.model = model

    def generate(self, product: NormalizedProduct, channel: Channel) -> GeneratedContent:
        raise NotImplementedError("T05")
