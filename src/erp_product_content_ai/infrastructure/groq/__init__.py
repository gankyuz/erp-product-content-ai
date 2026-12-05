"""Groq adapters (ADR 0002): content generator (T05) and fidelity judge (T06)."""

from erp_product_content_ai.infrastructure.groq.generator import (
    PROMPT_VERSION,
    GroqContentGenerator,
)
from erp_product_content_ai.infrastructure.groq.judge import GroqFidelityJudge

__all__ = ["PROMPT_VERSION", "GroqContentGenerator", "GroqFidelityJudge"]
