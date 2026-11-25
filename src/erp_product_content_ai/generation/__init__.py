"""Stage 3 — generate channel content."""

from erp_product_content_ai.generation.base import PROMPT_VERSION, ContentGenerator
from erp_product_content_ai.generation.fake import FakeGenerator
from erp_product_content_ai.generation.llm import LLMGenerator

__all__ = ["PROMPT_VERSION", "ContentGenerator", "FakeGenerator", "LLMGenerator"]
