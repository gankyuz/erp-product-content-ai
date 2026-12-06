"""The record of one Groq call (ADR 0006): what the API returned about its usage.

Shared by the generator and the fidelity judge, so both fill ``ModelCall`` the
same way: input and output tokens, and, when the API says them, the reasoning
tokens, the cached prompt tokens and the ``system_fingerprint`` (ADR 0002).
"""

from __future__ import annotations

from groq.types.chat import ChatCompletion

from erp_product_content_ai.application import ModelCall, ModelCallStage
from erp_product_content_ai.domain.shared import Channel, Sku


def model_call(
    response: ChatCompletion,
    *,
    stage: ModelCallStage,
    sku: Sku,
    channel: Channel,
    model: str,
    prompt_version: str,
    latency_seconds: float,
) -> ModelCall:
    usage = response.usage
    details = usage.completion_tokens_details if usage else None
    prompt_details = usage.prompt_tokens_details if usage else None
    return ModelCall(
        stage=stage,
        sku=sku,
        channel=channel,
        model=model,
        prompt_version=prompt_version,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
        latency_seconds=latency_seconds,
        reasoning_tokens=details.reasoning_tokens if details else None,
        cached_tokens=prompt_details.cached_tokens if prompt_details else None,
        system_fingerprint=response.system_fingerprint,
    )
