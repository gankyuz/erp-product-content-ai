"""GroqContentGenerator against a fake of the chat completions call (no network).

What the model receives (RN-02, RN-03, R02-S2, R07-A13), the fixed parameters of
ADR 0002, the conversion of the answer, the typed errors for the orchestrator
and the repair with the error findings only (RN-09).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import groq
import httpx
import pytest
from groq.types.chat import ChatCompletion

from erp_product_content_ai.application import ModelCall, ModelCallStage
from erp_product_content_ai.bootstrap import MissingSettingError, Settings
from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import (
    ChannelRules,
    FindingSeverity,
    ValidationFinding,
)
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import read_brand_style
from erp_product_content_ai.infrastructure.groq import (
    PROMPT_VERSION,
    GenerationError,
    GroqContentGenerator,
    InvalidStructuredOutputError,
    ModelUnavailableError,
    ProviderRequestError,
    RateLimitedError,
    TransientProviderError,
)
from erp_product_content_ai.infrastructure.groq.prompt import PromptTemplates
from tests.builders import a_draft, a_product

MODEL = "openai/gpt-oss-120b"
NOW = datetime(2026, 12, 5, 15, 30, tzinfo=UTC)
URL = "https://api.groq.com/openai/v1/chat/completions"

ANSWER: dict[str, Any] = {
    "title": "Caneca de cerâmica Aurora azul 350 ml",
    "short_description": "Caneca de cerâmica azul com 350 ml.",
    "long_description": "Para o seu café da manhã.\n\nFeita de cerâmica, na cor azul.",
    "bullets": ["Cerâmica", "350 ml", "Azul"],
    "meta_title": "Caneca de cerâmica azul 350 ml | Casa Aurora",
    "meta_description": "Caneca de cerâmica azul com 350 ml para o dia a dia.",
    "keywords": ["caneca", "cerâmica", "caneca azul"],
    "cited_attributes": ["material", "capacidade", "cor"],
}


def completion(
    content: str | None = None,
    *,
    finish_reason: str = "stop",
    reasoning_tokens: int | None = 120,
) -> ChatCompletion:
    usage: dict[str, Any] = {"prompt_tokens": 1500, "completion_tokens": 400, "total_tokens": 1900}
    if reasoning_tokens is not None:
        usage["completion_tokens_details"] = {"reasoning_tokens": reasoning_tokens}
    return ChatCompletion.model_validate(
        {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 0,
            "model": MODEL,
            "system_fingerprint": "fp_test",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": finish_reason,
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(ANSWER) if content is None else content,
                    },
                }
            ],
            "usage": usage,
        }
    )


class FakeCompletions:
    """Stands in for ``Groq().chat.completions.create``: records each request and
    answers from a queue (a completion or an exception to raise)."""

    def __init__(self, *answers: ChatCompletion | Exception) -> None:
        self.answers = list(answers) or [completion()]
        self.requests: list[dict[str, Any]] = []

    def __call__(self, **params: Any) -> ChatCompletion:
        self.requests.append(params)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    @property
    def last(self) -> dict[str, Any]:
        return self.requests[-1]


def generator(
    fake: FakeCompletions, channels: ChannelRules, model: str = MODEL
) -> GroqContentGenerator:
    return GroqContentGenerator(
        model,
        complete=fake,
        channel_rules=channels,
        brand_style=read_brand_style(),
        now=lambda: NOW,
    )


def messages(fake: FakeCompletions) -> list[dict[str, str]]:
    return list(fake.last["messages"])


def api_error(
    status: int, code: str | None = None, headers: dict[str, str] | None = None
) -> groq.APIStatusError:
    response = httpx.Response(status, headers=headers, request=httpx.Request("POST", URL))
    body = {"error": {"message": f"status {status}", "type": "invalid_request_error"}}
    if code:
        body["error"]["code"] = code
    classes: dict[int, type[groq.APIStatusError]] = {
        400: groq.BadRequestError,
        401: groq.AuthenticationError,
        404: groq.NotFoundError,
        422: groq.UnprocessableEntityError,
        429: groq.RateLimitError,
    }
    cls = classes.get(status, groq.InternalServerError if status >= 500 else groq.APIStatusError)
    return cls(f"status {status}", response=response, body=body)


# --- what the model receives -------------------------------------------------------


def test_rn02_model_receives_only_the_normalized_product_data(channels: ChannelRules) -> None:
    product = (
        a_product()
        .with_sku("SKU-98765")
        .priced_at(1234.5)
        .with_issue("supplier_text", message="texto copiado do fornecedor")
        .build()
    )
    fake = FakeCompletions()
    generator(fake, channels).generate(product, Channel.SITE)

    data_message = messages(fake)[-1]["content"]
    payload = json.loads(data_message.split("```json")[1].split("```")[0])
    assert payload == {
        "nome": "Caneca de cerâmica Aurora",
        "categoria": "cozinha",
        "atributos": [
            {"chave": "material", "valor": "cerâmica"},
            {"chave": "capacidade", "valor": 350, "unidade": "ml"},
            {"chave": "cor", "valor": "azul"},
        ],
    }
    everything = "\n".join(m["content"] for m in messages(fake))
    for leaked in ("SKU-98765", "1234", "fornecedor"):
        assert leaked not in everything


def test_rn02_instructions_forbid_anything_outside_the_product_data(
    channels: ChannelRules,
) -> None:
    fake = FakeCompletions()
    generator(fake, channels).generate(a_product().build(), Channel.SITE)
    system = messages(fake)[0]["content"]
    assert "não invente nada" in system
    assert "Não cite preço" in system


@pytest.mark.parametrize("channel", list(Channel))
def test_rn03_prompt_states_the_channel_limits_from_config(
    channels: ChannelRules, channel: Channel
) -> None:
    fake = FakeCompletions()
    generator(fake, channels).generate(a_product().build(), channel)

    system, user = (m["content"] for m in messages(fake))
    limits = channels.channels[channel]
    section = system.split(f"## Canal `{channel.value}`")[1].split("## Canal")[0]
    assert f"`title`: no máximo {limits.title_max} caracteres" in section
    assert f"no máximo {limits.short_description_max} caracteres" in section
    assert f"no máximo {limits.long_description_max} caracteres" in section
    assert f"no máximo {limits.bullets_max} tópicos" in section
    assert f"canal `{channel.value}`" in user


def test_rn03_meta_tags_are_targets_on_site_and_null_elsewhere(channels: ChannelRules) -> None:
    fake = FakeCompletions()
    generator(fake, channels).generate(a_product().build(), Channel.SITE)
    system = messages(fake)[0]["content"]

    meta = channels.channels[Channel.SITE].meta
    assert meta is not None
    site = system.split("## Canal `site`")[1].split("## Canal")[0]
    assert f"alvo de {meta.title_target} caracteres" in site
    assert f"alvo de {meta.description_target} caracteres" in site
    assert "não são limite rígido" in site
    marketplace = system.split("## Canal `marketplace`")[1].split("## Canal")[0]
    assert "`null` (o canal não tem meta tags)" in marketplace


def test_brand_style_guide_from_config_is_in_the_instructions(channels: ChannelRules) -> None:
    fake = FakeCompletions()
    generator(fake, channels).generate(a_product().build(), Channel.EMAIL)
    system = messages(fake)[0]["content"]
    assert "brand: Casa Aurora" in system
    assert 'segunda pessoa ("você")' in system
    assert "approved_examples_dir" not in system  # a project path, not style


def test_instructions_come_first_with_the_same_text_for_every_call(
    channels: ChannelRules,
) -> None:
    """Prompt cache (R07-A13): instructions, guide and limits are a fixed prefix."""
    fake = FakeCompletions()
    gen = generator(fake, channels)
    gen.generate(a_product().build(), Channel.SITE)
    first = messages(fake)
    gen.generate(a_product().named("Prato fundo").in_category("cozinha").build(), Channel.EMAIL)
    second = messages(fake)

    assert first[0] == second[0]
    assert first[0]["role"] == "system"
    assert "Caneca de cerâmica Aurora" not in first[0]["content"]
    assert first[1] != second[1]


def test_infantil_nbcal_asks_for_technical_description_without_promotion(
    channels: ChannelRules,
) -> None:
    """R02-S2: no promotional text for infantil_nbcal, technical description only."""
    bottle = (
        a_product().named("Mamadeira de polipropileno 240 ml").in_category("infantil_nbcal").build()
    )
    fake = FakeCompletions()
    gen = generator(fake, channels)
    gen.generate(bottle, Channel.SITE)
    user = messages(fake)[-1]["content"]
    system = messages(fake)[0]["content"]

    assert "só descrição técnica, sem texto promocional" in user
    assert "sem texto promocional ou persuasivo" in system
    assert "semelhança com o leite materno" in system

    gen.generate(a_product().build(), Channel.SITE)
    assert "infantil_nbcal" not in messages(fake)[-1]["content"]


def test_v2_forbids_safety_compliance_and_use_claims_without_an_attribute(
    channels: ChannelRules,
) -> None:
    """T16: the claims the policies refuse in sensitive categories (R02-P3) are
    forbidden in the instructions, with the categories read from the config."""
    fake = FakeCompletions()
    generator(fake, channels).generate(a_product().build(), Channel.SITE)
    system = messages(fake)[0]["content"]
    for claim in ('"uso seguro"', '"atende às normas"', '"ideal para"', '"indicado para"'):
        assert claim in system, claim
    for category in channels.review.sensitive_categories:
        assert f"`{category}`" in system
    assert "$" not in system  # every placeholder filled


def test_v1_stays_in_the_repository_as_history(channels: ChannelRules) -> None:
    v1 = PromptTemplates.load("v1")
    assert v1.version == "v1"
    assert '"atende às normas"' not in v1.system_message("brand: X", channels)


# --- parameters --------------------------------------------------------------------


def test_request_uses_the_fixed_parameters_of_adr_0002(channels: ChannelRules) -> None:
    fake = FakeCompletions()
    gen = generator(fake, channels)
    gen.generate(a_product().build(), Channel.SITE)
    first = fake.last
    gen.generate(a_product().build(), Channel.MARKETPLACE)

    assert first["model"] == MODEL
    assert first["stream"] is False
    assert 0.2 <= first["temperature"] <= 0.7
    assert first["seed"] == fake.last["seed"]
    assert first["max_completion_tokens"] >= 4096
    assert first["reasoning_format"] == "hidden"
    assert first["reasoning_effort"] == "low"

    response_format = first["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    schema = response_format["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"]) == set(ANSWER)


@pytest.mark.parametrize(
    ("model", "effort"),
    [
        ("openai/gpt-oss-120b", "low"),
        ("openai/gpt-oss-20b", "low"),
        ("qwen/qwen3.8-27b", "none"),
    ],
)
def test_reasoning_effort_follows_the_model_family(
    channels: ChannelRules, model: str, effort: str
) -> None:
    fake = FakeCompletions()
    generator(fake, channels, model).generate(a_product().build(), Channel.SITE)
    assert fake.last["reasoning_effort"] == effort
    assert fake.last["reasoning_format"] == "hidden"


def test_model_of_another_family_gets_no_reasoning_parameters(channels: ChannelRules) -> None:
    fake = FakeCompletions()
    generator(fake, channels, "outro/modelo").generate(a_product().build(), Channel.SITE)
    assert "reasoning_effort" not in fake.last
    assert "reasoning_format" not in fake.last


# --- the answer --------------------------------------------------------------------


def test_answer_becomes_a_draft_with_model_prompt_version_and_usage(
    channels: ChannelRules,
) -> None:
    product = a_product().build()
    gen = generator(FakeCompletions(), channels)
    draft = gen.generate(product, Channel.SITE)

    assert draft.sku == product.sku
    assert draft.channel == Channel.SITE
    assert draft.title == ANSWER["title"]
    assert draft.bullets == ANSWER["bullets"]
    assert draft.meta_title == ANSWER["meta_title"]
    assert draft.cited_attributes == ANSWER["cited_attributes"]
    assert draft.model == MODEL
    assert draft.prompt_version == PROMPT_VERSION == "v2"
    assert draft.generated_at == NOW
    assert (draft.input_tokens, draft.output_tokens) == (1500, 400)

    [call] = gen.calls
    assert isinstance(call, ModelCall)  # the run log record (ADR 0006)
    assert call.stage == ModelCallStage.GENERATE
    assert (call.sku, call.channel, call.model) == (draft.sku, Channel.SITE, MODEL)
    assert (call.input_tokens, call.output_tokens) == (1500, 400)
    assert call.reasoning_tokens == 120
    assert call.cached_tokens is None  # not in this answer
    assert call.system_fingerprint == "fp_test"
    assert call.prompt_version == "v2"


def test_null_meta_tags_become_empty_on_channels_without_them(channels: ChannelRules) -> None:
    answer = {**ANSWER, "meta_title": None, "meta_description": None}
    fake = FakeCompletions(completion(json.dumps(answer), reasoning_tokens=None))
    gen = generator(fake, channels)
    draft = gen.generate(a_product().build(), Channel.MARKETPLACE)
    assert (draft.meta_title, draft.meta_description) == ("", "")
    assert gen.calls[0].reasoning_tokens is None


@pytest.mark.parametrize(
    "answer",
    [
        completion(json.dumps({**ANSWER, "price": "R$ 10"})),  # extra key
        completion(json.dumps({k: v for k, v in ANSWER.items() if k != "title"})),
        completion("não é JSON"),
        completion(""),
        completion(json.dumps(ANSWER)[:50], finish_reason="length"),
    ],
    ids=["extra-key", "missing-field", "not-json", "empty", "cut-short"],
)
def test_answer_outside_the_schema_is_invalid_structured_output(
    channels: ChannelRules, answer: ChatCompletion
) -> None:
    gen = generator(FakeCompletions(answer), channels)
    with pytest.raises(InvalidStructuredOutputError):
        gen.generate(a_product().build(), Channel.SITE)
    assert len(gen.calls) == 1  # the tokens were spent all the same


# --- errors for the orchestrator ---------------------------------------------------


@pytest.mark.parametrize(
    ("error", "expected", "transient"),
    [
        (api_error(429, headers={"retry-after": "7"}), RateLimitedError, True),
        (api_error(404, "model_not_found"), ModelUnavailableError, False),
        (api_error(400, "model_decommissioned"), ModelUnavailableError, False),
        (api_error(400, "json_validate_failed"), InvalidStructuredOutputError, True),
        (api_error(422), InvalidStructuredOutputError, True),
        (api_error(500), TransientProviderError, True),
        (api_error(503), TransientProviderError, True),
        (groq.APITimeoutError(request=httpx.Request("POST", URL)), TransientProviderError, True),
        (api_error(401, "invalid_api_key"), ProviderRequestError, False),
        (api_error(400, "context_length_exceeded"), ProviderRequestError, False),
    ],
    ids=[
        "429",
        "404-model",
        "400-decommissioned",
        "400-schema",
        "422",
        "500",
        "503",
        "timeout",
        "401",
        "400-other",
    ],
)
def test_provider_failures_become_typed_errors(
    channels: ChannelRules,
    error: Exception,
    expected: type[GenerationError],
    transient: bool,
) -> None:
    gen = generator(FakeCompletions(error), channels)
    with pytest.raises(expected) as info:
        gen.generate(a_product().build(), Channel.SITE)
    assert info.value.transient is transient
    assert info.value.__cause__ is error


def test_rate_limit_carries_retry_after(channels: ChannelRules) -> None:
    gen = generator(FakeCompletions(api_error(429, headers={"retry-after": "7"})), channels)
    with pytest.raises(RateLimitedError) as info:
        gen.generate(a_product().build(), Channel.SITE)
    assert info.value.retry_after == 7.0

    gen = generator(FakeCompletions(api_error(429)), channels)
    with pytest.raises(RateLimitedError) as info:
        gen.generate(a_product().build(), Channel.SITE)
    assert info.value.retry_after is None


def test_unavailable_model_names_the_model(channels: ChannelRules) -> None:
    gen = generator(FakeCompletions(api_error(404, "model_not_found")), channels, "velho/modelo")
    with pytest.raises(ModelUnavailableError) as info:
        gen.generate(a_product().build(), Channel.SITE)
    assert info.value.model == "velho/modelo"


# --- repair (RN-09) ----------------------------------------------------------------


def _finding(severity: FindingSeverity, message: str, evidence: str | None) -> ValidationFinding:
    return ValidationFinding(
        rule="RN-02",
        check="numbers_in_source",
        severity=severity,
        field="long_description",
        message=message,
        evidence=evidence,
    )


def test_rn09_repair_sends_the_previous_draft_and_only_the_error_findings(
    channels: ChannelRules,
) -> None:
    product = a_product().build()
    previous = a_draft().for_product(product).with_extra_text("Suporta 90 graus.").build()
    error = _finding(FindingSeverity.ERROR, "number not present in source attributes", "90")
    warning = _finding(FindingSeverity.WARNING, "afirmação sem base segundo o juiz", "ideal")
    fake = FakeCompletions()
    gen = generator(fake, channels)
    generate_messages = (gen.generate(product, Channel.SITE), messages(fake))[1]

    draft = gen.repair(product, Channel.SITE, previous, [error, warning])

    sent = messages(fake)
    assert sent[:2] == generate_messages  # same prefix: same rules, same product data
    assert sent[2]["role"] == "assistant"
    assert json.loads(sent[2]["content"])["long_description"] == previous.long_description
    repair_request = sent[3]["content"]
    assert "number not present in source attributes" in repair_request
    assert '"90"' in repair_request
    assert "corrigindo só esses erros" in repair_request
    assert "sem base segundo o juiz" not in repair_request
    assert draft.prompt_version == PROMPT_VERSION
    assert gen.calls[-1].stage == "repair"


def test_rn09_repair_without_error_findings_fails_early(channels: ChannelRules) -> None:
    product = a_product().build()
    fake = FakeCompletions()
    warning = _finding(FindingSeverity.WARNING, "aviso", None)
    with pytest.raises(ValueError, match="at least one error"):
        generator(fake, channels).repair(
            product, Channel.SITE, a_draft().for_product(product).build(), [warning]
        )
    assert fake.requests == []


def test_repair_of_another_products_draft_fails_early(channels: ChannelRules) -> None:
    error = _finding(FindingSeverity.ERROR, "erro", None)
    other: Product = a_product().with_sku("OUTRO-1").build()
    with pytest.raises(ValueError, match="draft of"):
        generator(FakeCompletions(), channels).repair(
            a_product().build(), Channel.SITE, a_draft().for_product(other).build(), [error]
        )


# --- assembly ----------------------------------------------------------------------


def test_from_settings_needs_the_model_and_the_api_key() -> None:
    with pytest.raises(MissingSettingError, match="LLM_API_KEY"):
        GroqContentGenerator.from_settings(Settings(llm_model=MODEL))
    with pytest.raises(MissingSettingError, match="LLM_MODEL"):
        GroqContentGenerator.from_settings(Settings(llm_api_key="chave-falsa"))


def test_from_settings_client_makes_no_retries_and_has_a_timeout() -> None:
    """One retry layer only, in the orchestrator (ADR 0002, R07-A31)."""
    gen = GroqContentGenerator.from_settings(Settings(llm_model=MODEL, llm_api_key="chave-falsa"))
    client = gen._complete.__self__._client  # type: ignore[attr-defined]
    assert client.max_retries == 0
    assert client.timeout == 60.0
    assert gen.model == MODEL
    assert gen.prompt_version == PROMPT_VERSION


def test_settings_keep_the_api_key_out_of_repr() -> None:
    assert "chave-secreta" not in repr(Settings(llm_api_key="chave-secreta"))
