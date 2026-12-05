"""Fluent execution of the generation use case (ADR 0009, 7.5). The flow itself is T11."""

from __future__ import annotations

import pytest

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.application.use_cases import GenerateContent
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import (
    load_blocked_terms,
    load_catalog_rules,
    load_channel_rules,
)
from tests.fakes import (
    FakeGenerator,
    FakeJudge,
    FixedClock,
    InMemoryContentRepository,
    InMemoryProductSource,
    InMemoryRunLog,
)


def _use_case() -> GenerateContent:
    return GenerateContent(
        products=InMemoryProductSource(),
        generator=FakeGenerator(),
        judge=FakeJudge(),
        repository=InMemoryContentRepository(),
        run_log=InMemoryRunLog(),
        clock=FixedClock(),
        catalog_rules=load_catalog_rules(),
        channel_rules=load_channel_rules(),
        blocked_terms=load_blocked_terms(),
    )


def test_chain_builds_the_execution_configuration() -> None:
    query = ProductQuery.all().active().limit(50)
    run = (
        _use_case()
        .run()
        .for_channels(Channel.SITE, Channel.MARKETPLACE)
        .from_products(query)
        .with_max_concurrency(2)
    )
    assert run.channels == (Channel.SITE, Channel.MARKETPLACE)
    assert run.query == query
    assert run.max_concurrency == 2
    assert run.missing() == []


def test_calls_do_not_change_the_original() -> None:
    base = _use_case().run()
    base.for_channels(Channel.SITE).from_products(ProductQuery.all()).with_max_concurrency(4)
    assert (base.channels, base.query, base.max_concurrency) == ((), None, 1)


def test_execute_fails_early_saying_what_is_missing() -> None:
    with pytest.raises(ValueError, match=r"call for_channels\(\), from_products\(\)"):
        _use_case().run().execute()
    with pytest.raises(ValueError, match=r"call from_products\(\)$"):
        _use_case().run().for_channels(Channel.SITE).execute()


def test_execute_is_not_implemented_until_t11() -> None:
    run = _use_case().run().for_channels(Channel.EMAIL).from_products(ProductQuery.all())
    with pytest.raises(NotImplementedError, match="T11"):
        run.execute()


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda r: r.for_channels(), "at least one channel"),
        (lambda r: r.for_channels(Channel.SITE, Channel.SITE), "repeated channel"),
        (lambda r: r.with_max_concurrency(0), "at least 1"),
    ],
)
def test_invalid_configuration_fails_at_the_call(call: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call(_use_case().run())  # type: ignore[operator]
