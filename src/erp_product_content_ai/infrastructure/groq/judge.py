"""Fidelity judge on Groq (ADR 0006, ADR 0002).  Task: T06.

A second model call, with its own versioned prompt (``prompts/judge-v3/``; the
previous versions stay in ``prompts/`` as history), that
points out the claims of a draft with no basis in the product attributes:
qualities, benefits, approximate or spelled-out quantities, comparisons. What
the deterministic policies already check (numbers in digits, materials, blocked
terms) is left out of the prompt. Every claim becomes a ``warning`` (RN-05 sends
the draft to the human queue), with the excerpt of the text as evidence. The
judge never returns an ``error``: it is a model and can be wrong, so ``error``
stays for the deterministic policies (T16, human decision of 2026-12-06).

``judge-v2`` (T16) receives the store name of the brand guide
(``config/brand_style.yaml``, ``brand``), which the guide puts at the end of the
``meta_title`` (R03-A10), so the judge does not flag it as a claim.
``judge-v3`` (T17, ADR 0010) also asks for the ``reason`` in Brazilian
Portuguese, without technical keys: the review page shows it after its own
Portuguese prefix ("Afirmação sem base nos dados do produto: ...").

Same fixed parameters as the generator (JSON Schema in strict mode, hidden
reasoning, fixed seed, ``max_retries=0``, the same typed errors), with the
judge's reasoning effort: ``medium`` (ADR 0002, R07-A10).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from importlib.resources import files
from string import Template
from typing import TYPE_CHECKING, Any

import groq
from groq.types.chat import ChatCompletion
from pydantic import ValidationError

from erp_product_content_ai.application import ModelCall, ModelCallStage
from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import (
    ContentDraft,
    FindingSeverity,
    ValidationFinding,
)
from erp_product_content_ai.infrastructure.config import read_store_name
from erp_product_content_ai.infrastructure.groq.errors import InvalidStructuredOutputError
from erp_product_content_ai.infrastructure.groq.generator import (
    MAX_COMPLETION_TOKENS,
    SEED,
    TIMEOUT_SECONDS,
    CompletionCall,
    to_generation_error,
)
from erp_product_content_ai.infrastructure.groq.prompt import render_product
from erp_product_content_ai.infrastructure.groq.response import JudgeAnswer, UnsupportedClaim
from erp_product_content_ai.infrastructure.groq.usage import model_call

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings

JUDGE_PROMPT_VERSION = "judge-v3"
JUDGE_TEMPERATURE = 0.2  # lowest of ADR 0002's 0.2-0.7: the judge should be steady
# ADR 0002 / R07-A10: "medium" in the judge, for both candidate families.
JUDGE_REASONING_EFFORT = {"openai/gpt-oss-": "medium", "qwen/": "medium"}

_TEXT_FIELDS = (
    "title",
    "short_description",
    "long_description",
    "bullets",
    "meta_title",
    "meta_description",
)


@dataclass(frozen=True)
class JudgePrompt:
    version: str
    system: str
    user: Template

    @classmethod
    def load(cls, *, store_name: str, version: str = JUDGE_PROMPT_VERSION) -> JudgePrompt:
        """``store_name`` is the ``brand`` of the brand guide; ``judge-v1`` ignores it."""
        if not store_name.strip():
            raise ValueError("JudgePrompt needs the store name (brand in brand_style.yaml)")
        folder = files(__package__).joinpath("prompts", version)
        system = Template(folder.joinpath("system.md").read_text(encoding="utf-8"))
        return cls(
            version=version,
            system=system.substitute(store_name=store_name),
            user=Template(folder.joinpath("user.md").read_text(encoding="utf-8")),
        )

    def user_message(self, product: Product, draft: ContentDraft) -> str:
        return self.user.substitute(
            product=render_product(product),
            channel=draft.channel.value,
            draft=render_draft(draft),
        )


def render_draft(draft: ContentDraft) -> str:
    """The text fields of the draft that have content (empty ones say nothing)."""
    data = {name: getattr(draft, name) for name in _TEXT_FIELDS if getattr(draft, name)}
    return json.dumps(data, ensure_ascii=False, indent=2)


class GroqFidelityJudge:
    """``FidelityJudge`` port on Groq's chat completions (ADR 0006).

    Every call is appended to ``calls`` as a ``ModelCall`` of the ``judge`` stage.
    """

    def __init__(
        self,
        model: str,
        *,
        complete: CompletionCall,
        prompt: JudgePrompt,
    ) -> None:
        if not model.strip():
            raise ValueError("GroqFidelityJudge needs a model ID (LLM_JUDGE_MODEL)")
        self.model = model
        self.prompt = prompt
        self._complete = complete
        self.calls: list[ModelCall] = []

    @classmethod
    def from_settings(cls, settings: Settings) -> GroqFidelityJudge:
        """Needs ``LLM_JUDGE_MODEL`` and ``LLM_API_KEY`` (MissingSettingError otherwise)."""
        model = settings.require_llm_judge_model()
        client = groq.Groq(
            api_key=settings.require_llm_api_key(),
            max_retries=0,
            timeout=TIMEOUT_SECONDS,
        )
        prompt = JudgePrompt.load(store_name=read_store_name(settings.config_dir))
        return cls(model, complete=client.chat.completions.create, prompt=prompt)

    @property
    def prompt_version(self) -> str:
        return self.prompt.version

    def request(self, product: Product, draft: ContentDraft) -> dict[str, Any]:
        """Parameters of one call (ADR 0002, fixed parameters; judge effort)."""
        params: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.prompt.system},
                {"role": "user", "content": self.prompt.user_message(product, draft)},
            ],
            "response_format": JudgeAnswer.response_format(),
            "temperature": JUDGE_TEMPERATURE,
            "seed": SEED,
            "max_completion_tokens": MAX_COMPLETION_TOKENS,
            "stream": False,
        }
        effort = next(
            (e for prefix, e in JUDGE_REASONING_EFFORT.items() if self.model.startswith(prefix)),
            None,
        )
        if effort is not None:
            params["reasoning_format"] = "hidden"
            params["reasoning_effort"] = effort
        return params

    def judge(self, product: Product, draft: ContentDraft) -> list[ValidationFinding]:
        if draft.sku != product.sku:
            raise ValueError(f"judge() got the draft of {draft.sku} for {product.sku}")
        started = time.monotonic()
        try:
            response = self._complete(**self.request(product, draft))
        except groq.GroqError as exc:
            raise to_generation_error(exc, self.model) from exc
        latency = time.monotonic() - started
        if not isinstance(response, ChatCompletion):
            raise TypeError(f"expected a ChatCompletion, got {type(response).__name__}")
        self.calls.append(
            model_call(
                response,
                stage=ModelCallStage.JUDGE,
                sku=product.sku,
                channel=draft.channel,
                model=self.model,
                prompt_version=self.prompt_version,
                latency_seconds=latency,
            )
        )
        return [claim_finding(claim) for claim in _parse(response).claims]


def claim_finding(claim: UnsupportedClaim) -> ValidationFinding:
    """A claim of the judge as a ``warning``; ``params`` keeps the model's reason (ADR 0010)."""
    return ValidationFinding(
        rule="RN-02",
        check="fidelity_judge",
        severity=FindingSeverity.WARNING,
        field=claim.field,
        message=f"claim without basis in the product data: {claim.reason}",
        evidence=claim.excerpt,
        params={"reason": claim.reason},
    )


def _parse(response: ChatCompletion) -> JudgeAnswer:
    if not response.choices:
        raise InvalidStructuredOutputError("the judge's answer has no choices")
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise InvalidStructuredOutputError(
            f"the judge's answer was cut at max_completion_tokens={MAX_COMPLETION_TOKENS}"
        )
    content = choice.message.content
    if not content:
        raise InvalidStructuredOutputError("the judge's answer is empty")
    try:
        return JudgeAnswer.model_validate_json(content)
    except ValidationError as exc:
        raise InvalidStructuredOutputError(
            f"the judge's answer does not fit the schema: {exc}"
        ) from exc
