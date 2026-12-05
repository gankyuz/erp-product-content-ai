"""Orchestrates generation for products × channels (ADR 0006, RN-09).  Task: T11.

Flow per product and channel, fixed: generate -> validate (deterministic
policies) -> fidelity judge (model, warning) -> at most one repair with the
errors -> validate again -> route.

Around it: asyncio with a semaphore sized to the provider limits (R07),
retries only for transient provider failures (tenacity), cache keyed by
normalized attributes + channel + model + prompt version, and one ``ModelCall``
per model call in the ``RunLog``.

The fluent run (ADR 0009, 7.5) configures *the execution* (which products,
channels, concurrency), never the order of the steps:

    result = (
        app.generate_content()
        .for_channels(Channel.SITE, Channel.MARKETPLACE)
        .from_products(query)
        .with_max_concurrency(2)
        .execute()
    )
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Self

from erp_product_content_ai.application.ports import (
    Clock,
    ContentGenerator,
    ContentRepository,
    FidelityJudge,
    ProductSource,
    RunLog,
)
from erp_product_content_ai.application.queries import ProductQuery
from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules, ReviewRecord
from erp_product_content_ai.domain.shared import Channel


@dataclass(frozen=True)
class GenerateContent:
    """The use case with its ports. ``run()`` starts the fluent configuration."""

    products: ProductSource
    generator: ContentGenerator
    judge: FidelityJudge
    repository: ContentRepository
    run_log: RunLog
    clock: Clock
    catalog_rules: CatalogRules
    channel_rules: ChannelRules
    blocked_terms: BlockedTerms

    def run(self) -> GenerateContentRun:
        return GenerateContentRun(use_case=self)


@dataclass(frozen=True)
class GenerateContentRun:
    """Immutable configuration of one execution; ``execute()`` is the final operation."""

    use_case: GenerateContent
    channels: tuple[Channel, ...] = ()
    query: ProductQuery | None = None
    max_concurrency: int = 1  # sequential unless asked; provider limits in R07

    def for_channels(self, *channels: Channel) -> Self:
        if not channels:
            raise ValueError("for_channels() needs at least one channel")
        if len(set(channels)) != len(channels):
            raise ValueError(f"for_channels() got a repeated channel: {list(channels)}")
        unknown = [c for c in channels if c not in self.use_case.channel_rules.channels]
        if unknown:
            raise ValueError(f"no channel rules for {[c.value for c in unknown]}")
        return replace(self, channels=tuple(channels))

    def from_products(self, query: ProductQuery) -> Self:
        return replace(self, query=query)

    def with_max_concurrency(self, max_concurrency: int) -> Self:
        if max_concurrency < 1:
            raise ValueError(f"with_max_concurrency() must be at least 1, got {max_concurrency}")
        return replace(self, max_concurrency=max_concurrency)

    def missing(self) -> list[str]:
        """Calls still needed before ``execute()``."""
        out = []
        if not self.channels:
            out.append("for_channels()")
        if self.query is None:
            out.append("from_products()")
        return out

    def execute(self) -> list[ReviewRecord]:
        missing = self.missing()
        if missing:
            raise ValueError(f"generate_content() is not configured: call {', '.join(missing)}")
        raise NotImplementedError("T11")
