"""GroqFidelityJudge against a fake of the chat completions call (no network).

What the judge receives, the fixed parameters of ADR 0002 with the judge's
reasoning effort, the findings it returns (always warnings, evidence = excerpt),
the record of the call and the typed errors shared with the generator. Since
T16: the judge never returns an error, whatever it says, and ``judge-v2`` tells
the model the store name of the brand guide, read from the configuration.
"""

from __future__ import annotations

import json
from typing import Any

import groq
import httpx
import pytest
from groq.types.chat import ChatCompletion

from erp_product_content_ai.application import ModelCall, ModelCallStage
from erp_product_content_ai.domain.content import FindingSeverity
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import read_store_name
from erp_product_content_ai.infrastructure.groq import (
    JUDGE_PROMPT_VERSION,
    GroqFidelityJudge,
    InvalidStructuredOutputError,
    JudgePrompt,
    RateLimitedError,
)
from erp_product_content_ai.infrastructure.groq.response import JudgeAnswer
from tests.builders import a_draft, a_product

MODEL = "openai/gpt-oss-120b"
PROMPT = JudgePrompt.load(store_name="Loja Exemplo")
URL = "https://api.groq.com/openai/v1/chat/completions"
CLAIMS = {
    "claims": [
        {
            "field": "long_description",
            "excerpt": "material resistente",
            "reason": "nenhum atributo diz que o material é resistente",
        }
    ]
}


def completion(content: str, *, finish_reason: str = "stop") -> ChatCompletion:
    return ChatCompletion.model_validate(
        {
            "id": "chatcmpl-judge",
            "object": "chat.completion",
            "created": 0,
            "model": MODEL,
            "system_fingerprint": "fp_judge",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": finish_reason,
                    "message": {"role": "assistant", "content": content},
                }
            ],
            "usage": {
                "prompt_tokens": 900,
                "completion_tokens": 700,
                "total_tokens": 1600,
                "completion_tokens_details": {"reasoning_tokens": 600},
                "prompt_tokens_details": {"cached_tokens": 512},
            },
        }
    )


class FakeCompletions:
    def __init__(self, answer: ChatCompletion | Exception) -> None:
        self.answer = answer
        self.requests: list[dict[str, Any]] = []

    def __call__(self, **params: Any) -> ChatCompletion:
        self.requests.append(params)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def _judge(
    answer: ChatCompletion | Exception, model: str = MODEL
) -> tuple[GroqFidelityJudge, FakeCompletions]:
    fake = FakeCompletions(answer)
    return GroqFidelityJudge(model, complete=fake, prompt=PROMPT), fake


def _mug_and_draft() -> tuple[Any, Any]:
    mug = a_product().build()
    draft = a_draft().for_product(mug).with_extra_text("Material resistente.").build()
    return mug, draft


def test_claims_become_warnings_with_the_excerpt_as_evidence() -> None:
    judge, _ = _judge(completion(json.dumps(CLAIMS)))
    mug, draft = _mug_and_draft()
    [finding] = judge.judge(mug, draft)
    assert finding.severity == FindingSeverity.WARNING
    assert (finding.rule, finding.check) == ("RN-02", "fidelity_judge")
    assert finding.field == "long_description"
    assert finding.evidence == "material resistente"
    assert "resistente" in finding.message
    # the screen words it from the code and the model's reason (ADR 0010)
    assert finding.message_code == "fidelity_judge"
    assert finding.params == {"reason": "nenhum atributo diz que o material é resistente"}


def test_faithful_text_gives_no_finding() -> None:
    judge, _ = _judge(completion('{"claims": []}'))
    assert judge.judge(*_mug_and_draft()) == []


def test_the_judge_sees_the_product_data_and_the_text_only() -> None:
    judge, fake = _judge(completion('{"claims": []}'))
    product = a_product().with_sku("SKU-98765").priced_at(1234.5).build()
    draft = a_draft().for_product(product).with_extra_text("Material resistente.").build()
    judge.judge(product, draft)

    system, user = (m["content"] for m in fake.requests[0]["messages"])
    assert "afirmação" in system and "Caneca" not in system  # fixed prefix (R07-A13)
    data = json.loads(user.split("```json")[1].split("```")[0])
    assert data["nome"] == product.name
    text = json.loads(user.split("```json")[2].split("```")[0])
    assert "Material resistente." in text["long_description"]
    assert "SKU-98765" not in user and "1234" not in user


def test_prompt_leaves_out_what_the_deterministic_policies_check() -> None:
    judge, fake = _judge(completion('{"claims": []}'))
    judge.judge(*_mug_and_draft())
    system = fake.requests[0]["messages"][0]["content"]
    assert "Números escritos com algarismos, nomes de materiais e termos proibidos" in system
    assert "outra unidade equivalente" in system


def test_fixed_parameters_with_the_judge_reasoning_effort() -> None:
    judge, fake = _judge(completion('{"claims": []}'))
    judge.judge(*_mug_and_draft())
    params = fake.requests[0]
    assert params["model"] == MODEL
    assert params["reasoning_effort"] == "medium"  # ADR 0002: medium in the judge
    assert params["reasoning_format"] == "hidden"
    assert 0.2 <= params["temperature"] <= 0.7
    assert params["stream"] is False
    schema = params["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert "$ref" not in json.dumps(schema["schema"])  # nested model inlined


def test_strict_schema_requires_every_field_and_forbids_extras() -> None:
    schema = JudgeAnswer.response_format()["json_schema"]["schema"]
    claim = schema["properties"]["claims"]["items"]
    assert claim["additionalProperties"] is False
    assert set(claim["required"]) == {"field", "excerpt", "reason"}
    assert schema["additionalProperties"] is False


def test_each_call_is_recorded_with_what_the_api_returned() -> None:
    judge, _ = _judge(completion('{"claims": []}'))
    mug, draft = _mug_and_draft()
    judge.judge(mug, draft)
    [call] = judge.calls
    assert isinstance(call, ModelCall)
    assert call.stage == ModelCallStage.JUDGE
    assert (call.sku, call.channel, call.model) == (mug.sku, Channel.SITE, MODEL)
    assert call.prompt_version == JUDGE_PROMPT_VERSION == "judge-v3"
    assert (call.input_tokens, call.output_tokens) == (900, 700)
    assert (call.reasoning_tokens, call.cached_tokens) == (600, 512)
    assert call.system_fingerprint == "fp_judge"


@pytest.mark.parametrize(
    "answer",
    [
        completion('{"claims": [{"field": "long_description"}]}'),
        completion(""),
        completion('{"claims": []}', finish_reason="length"),
    ],
)
def test_broken_answer_is_an_invalid_structured_output(answer: ChatCompletion) -> None:
    judge, _ = _judge(answer)
    with pytest.raises(InvalidStructuredOutputError):
        judge.judge(*_mug_and_draft())


def test_provider_failure_becomes_the_typed_error() -> None:
    response = httpx.Response(429, headers={"retry-after": "3"}, request=httpx.Request("POST", URL))
    error = groq.RateLimitError("slow down", response=response, body=None)
    judge, _ = _judge(error)
    with pytest.raises(RateLimitedError) as info:
        judge.judge(*_mug_and_draft())
    assert info.value.retry_after == 3.0


def test_model_is_required_and_drafts_must_match_the_product() -> None:
    with pytest.raises(ValueError, match="LLM_JUDGE_MODEL"):
        GroqFidelityJudge(" ", complete=FakeCompletions(completion("{}")), prompt=PROMPT)
    judge, _ = _judge(completion('{"claims": []}'))
    other = a_draft().for_product(a_product().with_sku("OUTRO").build()).build()
    with pytest.raises(ValueError, match="draft of OUTRO"):
        judge.judge(a_product().build(), other)


def test_judge_findings_are_never_errors() -> None:
    # T16: error is only for deterministic rules; the judge is a model and can be
    # wrong, so even a claim the model calls serious is a warning (RN-05 queue).
    many = {
        "claims": [
            {"field": f, "excerpt": e, "reason": "grave: alegação de segurança sem base"}
            for f, e in [
                ("long_description", "uso seguro"),
                ("title", "o melhor"),
                ("meta_title", "Casa Aurora"),
            ]
        ]
    }
    judge, _ = _judge(completion(json.dumps(many)))
    found = judge.judge(*_mug_and_draft())
    assert len(found) == 3
    assert {f.severity for f in found} == {FindingSeverity.WARNING}


def test_v2_allows_the_store_name_of_the_brand_guide_in_the_meta_tags() -> None:
    judge, fake = _judge(completion('{"claims": []}'))
    judge.judge(*_mug_and_draft())
    system = fake.requests[0]["messages"][0]["content"]
    assert "`Loja Exemplo`, no `meta_title` e na `meta_description`" in system
    assert "$" not in system  # every placeholder filled


def test_from_settings_takes_the_store_name_from_the_brand_guide() -> None:
    assert read_store_name() == "Casa Aurora"
    prompt = JudgePrompt.load(store_name=read_store_name())
    assert "Casa Aurora" in prompt.system
    assert prompt.version == "judge-v3"


def test_store_name_is_required_and_v1_and_v2_stay_as_history() -> None:
    with pytest.raises(ValueError, match="store name"):
        JudgePrompt.load(store_name=" ")
    v1 = JudgePrompt.load(store_name="Loja Exemplo", version="judge-v1")
    assert "Loja Exemplo" not in v1.system
    v2 = JudgePrompt.load(store_name="Loja Exemplo", version="judge-v2")
    assert "Loja Exemplo" in v2.system and "português do Brasil" not in v2.system


def test_v3_asks_for_the_reason_in_brazilian_portuguese() -> None:
    judge, fake = _judge(completion('{"claims": []}'))
    judge.judge(*_mug_and_draft())
    system = fake.requests[0]["messages"][0]["content"]
    assert "Escreva-a sempre em português do Brasil" in system
    assert "Afirmação sem base nos dados do produto:" in system
