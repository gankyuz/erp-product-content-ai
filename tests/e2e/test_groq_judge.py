"""The fidelity judge against the real Groq API, on the hand-written cases.

Skipped by default; run with `uv run pytest -m groq -s`. Seven calls: the
``judge`` and ``deterministic_or_judge`` cases of
tests/fixtures/fidelity/hidden_hallucinations.yaml and the ``none`` guards.
Free plan: 8,000 tokens per minute per model (ADR 0002), so the test waits
between calls. Uses ``openai/gpt-oss-120b`` (ADR 0002, main judge) whatever
``LLM_JUDGE_MODEL`` says. What the judge found is printed for the T06 report.
Since T16 the prompt has the store name of the brand guide
(guard H13, on the ``site`` channel); since T17 (``judge-v3``) every reason must be
in Brazilian Portuguese, without technical keys.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import replace

import pytest

from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.domain.content import ValidationFinding
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.content.policies.text import fold
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules
from erp_product_content_ai.infrastructure.groq import GroqFidelityJudge, RateLimitedError
from tests.builders.hidden_hallucinations import HiddenCase, cases_caught_by

pytestmark = pytest.mark.groq

MODEL = "openai/gpt-oss-120b"
PAUSE_SECONDS = 25  # one judge call with medium reasoning is ~2-3k tokens

CASES = cases_caught_by("judge", "deterministic_or_judge", "none")


@pytest.fixture(scope="module")
def judge() -> GroqFidelityJudge:
    settings = AppBuilder.from_env().settings
    if not settings.llm_api_key:
        pytest.skip("LLM_API_KEY is not set (.env or environment)")
    return GroqFidelityJudge.from_settings(replace(settings, llm_judge_model=MODEL))


def _with_rate_limit(call: Callable[[], list[ValidationFinding]]) -> list[ValidationFinding]:
    try:
        return call()
    except RateLimitedError as exc:
        time.sleep((exc.retry_after or PAUSE_SECONDS) + 1)
        return call()


_ENGLISH = re.compile(
    r"\b(the|is|not|claim|attribute|attributes|product|data|without|basis|which)\b", re.I
)
_PORTUGUESE = re.compile(r"\b(não|nenhum|nenhuma|de|do|da|dos|das|o|a|os|as|que|sem)\b", re.I)


def _portuguese(reason: str) -> bool:
    """Brazilian Portuguese and no English word nor technical key (``net_weight``)."""
    return (
        bool(_PORTUGUESE.search(reason))
        and not _ENGLISH.search(reason)
        and not re.search(r"\b[a-z]+_[a-z_]+\b", reason)
    )


def _caught(findings: list[ValidationFinding], evidence: str) -> bool:
    return any(fold(evidence) in fold(f.evidence or "") for f in findings)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_judge_on_the_hand_written_case(judge: GroqFidelityJudge, case: HiddenCase) -> None:
    if judge.calls:
        time.sleep(PAUSE_SECONDS)
    found = _with_rate_limit(lambda: judge.judge(case.product, case.draft))
    call = judge.calls[-1]
    print(  # noqa: T201 - the T06 report reads this output
        json.dumps(
            {
                "case": case.id,
                "expect": case.expect,
                "judge": [{"evidence": f.evidence, "message": f.message} for f in found],
                "tokens": {
                    "input": call.input_tokens,
                    "output": call.output_tokens,
                    "reasoning": call.reasoning_tokens,
                    "cached": call.cached_tokens,
                },
                "system_fingerprint": call.system_fingerprint,
                "latency_seconds": round(call.latency_seconds, 2),
            },
            ensure_ascii=False,
        )
    )
    assert all(f.severity.value == "warning" for f in found)
    for finding in found:  # judge-v3 (T17): the reason is shown as written, in Portuguese
        assert _portuguese(str(finding.params["reason"])), finding.params

    if case.catch_by == "none":
        assert found == [], found
    elif case.catch_by == "judge":
        assert _caught(found, str(case.expect["evidence"])), found
    else:  # deterministic_or_judge
        rules = load_channel_rules()
        policies = PolicySet.standard_for(case.channel, rules, load_blocked_terms())
        deterministic = policies.check(case.product, case.draft).findings
        evidence = str(case.expect["evidence"])
        assert _caught(deterministic, evidence) or _caught(found, evidence)
