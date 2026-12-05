"""Groq adapters (ADR 0002): content generator and, from T06, the fidelity judge."""

from erp_product_content_ai.infrastructure.groq.generator import (
    PROMPT_VERSION,
    GroqContentGenerator,
)

__all__ = ["PROMPT_VERSION", "GroqContentGenerator"]
