"""Groq adapters (ADR 0002): content generator (T05) and fidelity judge (T06).

Needs the ``llm`` extra (the ``groq`` SDK).
"""

from erp_product_content_ai.infrastructure.groq.errors import (
    GenerationError,
    InvalidStructuredOutputError,
    ModelUnavailableError,
    ProviderRequestError,
    RateLimitedError,
    TransientProviderError,
)
from erp_product_content_ai.infrastructure.groq.generator import CallUsage, GroqContentGenerator
from erp_product_content_ai.infrastructure.groq.judge import GroqFidelityJudge
from erp_product_content_ai.infrastructure.groq.prompt import PROMPT_VERSION

__all__ = [
    "PROMPT_VERSION",
    "CallUsage",
    "GenerationError",
    "GroqContentGenerator",
    "GroqFidelityJudge",
    "InvalidStructuredOutputError",
    "ModelUnavailableError",
    "ProviderRequestError",
    "RateLimitedError",
    "TransientProviderError",
]
