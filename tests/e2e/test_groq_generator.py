"""Against the real Groq API. Skipped by default; run with `uv run pytest -m groq -s`.

At most 3 products (Free plan: 8,000 tokens per minute per model, ADR 0002), each
generated once and, if the deterministic policies find errors, repaired once
(RN-09). Uses ``openai/gpt-oss-120b`` whatever ``LLM_MODEL`` says. The drafts,
token counts and policy results are printed for the human review of T05.

T16 adds one more call: a single ``infantil_nbcal`` draft with prompt v2, checked
by the standard ``PolicySet`` of the channel, without repair. Run it alone with
``-k nbcal_v2``.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import replace

import pytest

from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft, ValidationReport
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules
from erp_product_content_ai.infrastructure.groq import GroqContentGenerator, RateLimitedError
from tests.builders import a_product, policies_for

pytestmark = pytest.mark.groq

MODEL = "openai/gpt-oss-120b"
PAUSE_SECONDS = 20  # about 3 calls per minute fit in 8,000 TPM (R07, "Impacto no projeto")

PRODUCTS: list[tuple[Product, Channel]] = [
    (a_product().with_attribute("brand", "Aurora").build(), Channel.SITE),  # ceramic mug
    (
        a_product()
        .with_sku("CAM-010")
        .named("Camiseta básica Aurora")
        .in_category("moda")
        .without_attributes()
        .with_attribute("brand", "Aurora")
        .with_attribute("gender", "Feminino")
        .with_attribute("size", "M")
        .with_attribute("color", "Verde")
        .with_attribute("composition", "100% algodão")
        .build(),
        Channel.MARKETPLACE,
    ),
    (
        a_product()
        .with_sku("MAM-240")
        .named("Mamadeira Aurora 240 ml")
        .in_category("infantil_nbcal")
        .without_attributes()
        .with_attribute("brand", "Aurora")
        .with_attribute("material", "polipropileno")
        .with_attribute("capacity", 240, "ml")
        .with_attribute("age_range", "A partir de 6 meses")
        .build(),
        Channel.SITE,
    ),
]


@pytest.fixture(scope="module")
def generator() -> GroqContentGenerator:
    settings = AppBuilder.from_env().settings
    if not settings.llm_api_key:
        pytest.skip("LLM_API_KEY is not set (.env or environment)")
    return GroqContentGenerator.from_settings(replace(settings, llm_model=MODEL))


def _with_rate_limit(call: Callable[[], ContentDraft]) -> ContentDraft:
    try:
        return call()
    except RateLimitedError as exc:
        time.sleep((exc.retry_after or PAUSE_SECONDS) + 1)
        return call()


def _show(product: Product, draft: ContentDraft, report: ValidationReport) -> None:
    print(  # noqa: T201 - the human review of T05 reads this output
        json.dumps(
            {
                "sku": product.sku,
                "channel": draft.channel.value,
                "draft": draft.model_dump(mode="json", exclude={"generated_at"}),
                "errors": [f.model_dump(mode="json") for f in report.errors],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


@pytest.mark.parametrize(("product", "channel"), PRODUCTS, ids=[p.sku for p, _ in PRODUCTS])
def test_real_draft_passes_the_channel_policies(
    generator: GroqContentGenerator, product: Product, channel: Channel
) -> None:
    if generator.calls:
        time.sleep(PAUSE_SECONDS)
    policies = policies_for(channel)

    draft = _with_rate_limit(lambda: generator.generate(product, channel))
    report = policies.check(product, draft)
    _show(product, draft, report)
    if not report.passed:  # RN-09: one repair with the errors
        time.sleep(PAUSE_SECONDS)
        errors = report.errors
        draft = _with_rate_limit(lambda: generator.repair(product, channel, draft, errors))
        report = policies.check(product, draft)
        _show(product, draft, report)

    for call in generator.calls:
        if call.sku == product.sku:
            print(call)  # noqa: T201
    assert draft.model == MODEL
    assert draft.input_tokens > 0 and draft.output_tokens > 0
    assert report.passed, report.errors


# NBC-0014 of the end-to-end runs of 2026-12-06 (cases H11 and H12).
NBCAL_BOTTLE = (
    a_product()
    .with_sku("NBC-0014")
    .named("Mamadeira de polipropileno 150 ml Ninar Baby")
    .in_category("infantil_nbcal")
    .without_attributes()
    .with_attribute("brand", "Ninar Baby")
    .with_attribute("material", "polipropileno")
    .with_attribute("capacity", 150, "ml")
    .build()
)


def test_nbcal_v2_draft_has_no_safety_claim_nor_promotion(
    generator: GroqContentGenerator,
) -> None:
    """T16: prompt v2 forbids safety, compliance and use claims (R02-P3) and keeps
    the no-promotion rule of infantil_nbcal (R02-S2). One call, no repair."""
    assert generator.prompt_version == "v2"
    if generator.calls:
        time.sleep(PAUSE_SECONDS)
    channel = Channel.SITE
    policies = PolicySet.standard_for(channel, load_channel_rules(), load_blocked_terms())
    draft = _with_rate_limit(lambda: generator.generate(NBCAL_BOTTLE, channel))
    report = policies.check(NBCAL_BOTTLE, draft)
    print(  # noqa: T201 - the T16 report reads this output
        json.dumps(
            {
                "sku": NBCAL_BOTTLE.sku,
                "prompt_version": draft.prompt_version,
                "draft": draft.model_dump(mode="json", exclude={"generated_at"}),
                "findings": [
                    {"check": f.check, "severity": f.severity.value, "evidence": f.evidence}
                    for f in report.findings
                ],
                "tokens": {"input": draft.input_tokens, "output": draft.output_tokens},
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    claims = [f for f in report.findings if f.check in {"blocked_terms", "nbcal_promotion"}]
    assert claims == []
