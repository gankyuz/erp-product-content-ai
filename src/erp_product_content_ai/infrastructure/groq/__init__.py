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
from erp_product_content_ai.infrastructure.groq.generator import GroqContentGenerator
from erp_product_content_ai.infrastructure.groq.judge import (
    JUDGE_PROMPT_VERSION,
    GroqFidelityJudge,
    JudgePrompt,
)
from erp_product_content_ai.infrastructure.groq.prompt import PROMPT_VERSION

__all__ = [
    "JUDGE_PROMPT_VERSION",
    "PROMPT_VERSION",
    "GenerationError",
    "GroqContentGenerator",
    "GroqFidelityJudge",
    "InvalidStructuredOutputError",
    "JudgePrompt",
    "ModelUnavailableError",
    "ProviderRequestError",
    "RateLimitedError",
    "TransientProviderError",
]
