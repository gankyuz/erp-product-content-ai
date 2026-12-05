"""Real generator on Groq (open-weight models, ADR 0002).  Task: T05.

One synchronous chat completion per call, with the fixed parameters of ADR 0002:
JSON Schema in strict mode, hidden reasoning with an explicit effort per model
family, room in ``max_completion_tokens`` for the reasoning, temperature in
0.2-0.7 and a fixed seed. The client makes no retries (``max_retries=0``):
retries belong to the orchestrator (T11), driven by the typed errors.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import groq
from groq.types.chat import ChatCompletion
from pydantic import ValidationError

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import (
    ChannelRules,
    ContentDraft,
    FindingSeverity,
    ValidationFinding,
)
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_channel_rules, read_brand_style
from erp_product_content_ai.infrastructure.groq.errors import (
    GenerationError,
    InvalidStructuredOutputError,
    ModelUnavailableError,
    ProviderRequestError,
    RateLimitedError,
    TransientProviderError,
)
from erp_product_content_ai.infrastructure.groq.prompt import PromptTemplates
from erp_product_content_ai.infrastructure.groq.response import DraftAnswer

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings

TIMEOUT_SECONDS = 60.0  # R07-A31
MAX_COMPLETION_TOKENS = 4096  # reasoning counts here; a short cap cuts the JSON (R07-A10)
TEMPERATURE = 0.4  # never 0, which Groq turns into 1e-8 (R07-A29)
SEED = 20261205  # fixed, though it does not guarantee determinism (R07-A32)

# Reasoning effort per model family (ADR 0002, R07-A10). A model of another
# family gets no reasoning parameters at all.
REASONING_EFFORT = {"openai/gpt-oss-": "low", "qwen/": "none"}

_MODEL_GONE = frozenset({"model_not_found", "model_decommissioned"})
_SCHEMA_REJECTED = "json_validate_failed"

CompletionCall = Callable[..., object]
"""``Groq().chat.completions.create``, or a fake of it in tests."""


@dataclass(frozen=True)
class CallUsage:
    """Usage of one model call (ADR 0006). ``ContentDraft`` keeps input and output
    tokens; reasoning tokens, cache hits and the fingerprint only fit here."""

    stage: str  # "generate" or "repair"
    sku: str
    channel: Channel
    model: str
    prompt_version: str
    input_tokens: int
    output_tokens: int  # includes the reasoning tokens
    reasoning_tokens: int | None
    cached_tokens: int | None
    system_fingerprint: str | None
    latency_seconds: float


def reasoning_effort_for(model: str) -> str | None:
    return next((e for prefix, e in REASONING_EFFORT.items() if model.startswith(prefix)), None)


class GroqContentGenerator:
    """``ContentGenerator`` port on Groq's chat completions.

    The model sees only the normalized product data (RN-02), the brand guide and
    the limits of the channels (RN-03); ``repair()`` adds the error findings of
    the previous draft and asks to fix only those (RN-09). Every call is appended
    to ``calls``.
    """

    def __init__(
        self,
        model: str,
        *,
        complete: CompletionCall,
        channel_rules: ChannelRules,
        brand_style: str,
        templates: PromptTemplates | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not model.strip():
            raise ValueError("GroqContentGenerator needs a model ID (LLM_MODEL)")
        self.model = model
        self.templates = templates or PromptTemplates.load()
        self.channel_rules = channel_rules
        self._complete = complete
        self._now = now
        self._system = self.templates.system_message(brand_style, channel_rules)
        self.calls: list[CallUsage] = []

    @classmethod
    def from_settings(cls, settings: Settings) -> GroqContentGenerator:
        """Needs ``LLM_MODEL`` and ``LLM_API_KEY`` (MissingSettingError otherwise)."""
        model = settings.require_llm_model()
        client = groq.Groq(
            api_key=settings.require_llm_api_key(),
            max_retries=0,
            timeout=TIMEOUT_SECONDS,
        )
        return cls(
            model,
            complete=client.chat.completions.create,
            channel_rules=load_channel_rules(settings.config_dir),
            brand_style=read_brand_style(settings.config_dir),
        )

    @property
    def prompt_version(self) -> str:
        return self.templates.version

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        return self._call("generate", product, channel, self._messages(product, channel))

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        """New draft from the previous one and its *error* findings (warnings are
        not sent: they go to the review queue, not to the repair)."""
        if draft.sku != product.sku or draft.channel != channel:
            raise ValueError(
                f"repair() got the draft of {draft.sku}/{draft.channel.value} "
                f"for {product.sku}/{channel.value}"
            )
        to_fix = [f for f in errors if f.severity == FindingSeverity.ERROR]
        if not to_fix:
            raise ValueError("repair() needs at least one error finding (RN-09)")
        messages = [
            *self._messages(product, channel),
            {"role": "assistant", "content": DraftAnswer.from_draft(draft).model_dump_json()},
            {"role": "user", "content": self.templates.repair_message(channel, to_fix)},
        ]
        return self._call("repair", product, channel, messages)

    def _messages(self, product: Product, channel: Channel) -> list[dict[str, str]]:
        if channel not in self.channel_rules.channels:
            raise ValueError(f"no channel rules for {channel.value!r}")
        return [
            {"role": "system", "content": self._system},
            {"role": "user", "content": self.templates.user_message(product, channel)},
        ]

    def request(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        """Parameters of one call (ADR 0002, fixed parameters)."""
        params: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "response_format": DraftAnswer.response_format(),
            "temperature": TEMPERATURE,
            "seed": SEED,
            "max_completion_tokens": MAX_COMPLETION_TOKENS,
            "stream": False,
        }
        effort = reasoning_effort_for(self.model)
        if effort is not None:
            params["reasoning_format"] = "hidden"
            params["reasoning_effort"] = effort
        return params

    def _call(
        self,
        stage: str,
        product: Product,
        channel: Channel,
        messages: list[dict[str, str]],
    ) -> ContentDraft:
        started = time.monotonic()
        try:
            response = self._complete(**self.request(messages))
        except groq.GroqError as exc:
            raise to_generation_error(exc, self.model) from exc
        latency = time.monotonic() - started
        if not isinstance(response, ChatCompletion):
            raise TypeError(f"expected a ChatCompletion, got {type(response).__name__}")

        usage = response.usage
        details = usage.completion_tokens_details if usage else None
        prompt_details = usage.prompt_tokens_details if usage else None
        input_tokens = usage.prompt_tokens if usage else 0
        output_tokens = usage.completion_tokens if usage else 0
        self.calls.append(
            CallUsage(
                stage=stage,
                sku=product.sku,
                channel=channel,
                model=self.model,
                prompt_version=self.prompt_version,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                reasoning_tokens=details.reasoning_tokens if details else None,
                cached_tokens=prompt_details.cached_tokens if prompt_details else None,
                system_fingerprint=response.system_fingerprint,
                latency_seconds=latency,
            )
        )

        answer = _parse(response)
        return ContentDraft(
            sku=product.sku,
            channel=channel,
            title=answer.title,
            short_description=answer.short_description,
            long_description=answer.long_description,
            bullets=answer.bullets,
            meta_title=answer.meta_title or "",
            meta_description=answer.meta_description or "",
            keywords=answer.keywords,
            cited_attributes=answer.cited_attributes,
            model=self.model,
            prompt_version=self.prompt_version,
            generated_at=self._now(),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )


def _parse(response: ChatCompletion) -> DraftAnswer:
    if not response.choices:
        raise InvalidStructuredOutputError("the answer has no choices")
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise InvalidStructuredOutputError(
            f"the answer was cut at max_completion_tokens={MAX_COMPLETION_TOKENS}"
        )
    content = choice.message.content
    if not content:
        raise InvalidStructuredOutputError("the answer is empty")
    try:
        return DraftAnswer.model_validate_json(content)
    except ValidationError as exc:
        raise InvalidStructuredOutputError(f"the answer does not fit the schema: {exc}") from exc


def to_generation_error(exc: groq.GroqError, model: str) -> GenerationError:
    """Map an SDK failure to the typed errors the orchestrator acts on (R07-A18 to A20)."""
    if isinstance(exc, groq.APIConnectionError):  # includes APITimeoutError
        return TransientProviderError(f"provider unreachable: {exc}")
    if not isinstance(exc, groq.APIStatusError):
        return ProviderRequestError(f"unexpected provider failure: {exc}")
    status, code = exc.status_code, _error_code(exc.body)
    message = f"{status} {code or ''}: {exc.message}".replace("  ", " ")
    if status == 429:
        return RateLimitedError(message, retry_after=_retry_after(exc))
    if status == 404 or code in _MODEL_GONE:
        return ModelUnavailableError(message, model=model)
    if code == _SCHEMA_REJECTED or status == 422:
        return InvalidStructuredOutputError(message)
    if status >= 500 or status == 498:  # 498: flex tier over capacity (R07-A14)
        return TransientProviderError(message)
    return ProviderRequestError(message)


def _error_code(body: object) -> str | None:
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict) and isinstance(inner.get("code"), str):
            return str(inner["code"])
    return None


def _retry_after(exc: groq.APIStatusError) -> float | None:
    value = exc.response.headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:  # an HTTP date: let the orchestrator use its own backoff
        return None
