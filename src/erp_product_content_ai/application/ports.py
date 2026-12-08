"""Ports: the interfaces the use cases depend on (ADR 0009, section 5).

Real implementations live in ``infrastructure/``; test implementations in
``tests/fakes/``. Use cases receive them through their constructor.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from erp_product_content_ai.application.queries import ProductQuery
from erp_product_content_ai.domain.catalog import Product, RawProduct
from erp_product_content_ai.domain.content import ContentDraft, ContentItem, ValidationFinding
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel, Sku


class ProductSource(Protocol):
    """Reads products from the ERP (stage 1). Real: ``OdooProductSource`` (T03)."""

    def fetch(self, query: ProductQuery) -> Iterable[RawProduct]: ...


class ContentGenerator(Protocol):
    """Writes a draft for one channel (stage 3). Real: ``GroqContentGenerator`` (T05)."""

    def generate(self, product: Product, channel: Channel) -> ContentDraft: ...

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        """New draft that receives the validation errors (ADR 0006, RN-09)."""
        ...


class FidelityJudge(Protocol):
    """Second model call: claims without basis in the attributes, as warnings (ADR 0006)."""

    def judge(self, product: Product, draft: ContentDraft) -> list[ValidationFinding]: ...


class ContentRepository(Protocol):
    """Stores content for the review queue (T08). Real: ``SqliteContentRepository``."""

    def save(self, item: ContentItem) -> None: ...

    def get(self, sku: Sku, channel: Channel) -> ContentItem | None: ...

    def pending(self) -> list[ContentItem]:
        """Content waiting for a human (PENDING_REVIEW), in arrival order."""
        ...

    def publishable(self, channel: Channel) -> list[ContentItem]:
        """Content of ``channel`` that may go to the ERP (RN-07): AUTO_APPROVED,
        APPROVED or EDITED, in arrival order."""
        ...


class Publisher(Protocol):
    """Writes approved content to the ERP (stage 7, RN-07). Dry run unless told otherwise."""

    def publish(self, item: ContentItem, *, dry_run: bool = True) -> PublishResult: ...


class ModelCallStage(StrEnum):
    GENERATE = "generate"
    JUDGE = "judge"
    REPAIR = "repair"


@dataclass(frozen=True)
class ModelCall:
    """One model call, as ADR 0006 asks to record it (basis of the evaluation, T10)."""

    stage: ModelCallStage
    sku: Sku
    channel: Channel
    model: str
    prompt_version: str
    input_tokens: int
    output_tokens: int  # includes the reasoning tokens
    latency_seconds: float
    # What the provider returned, None when it did not say (ADR 0002, R07-A13, A32).
    reasoning_tokens: int | None = None
    cached_tokens: int | None = None
    system_fingerprint: str | None = None
    errors: int = 0  # validation result after the call
    warnings: int = 0
    estimated_cost: float | None = None  # None until prices are known


class RunLog(Protocol):
    """Log of model calls (data/runs/). Real: ``JsonlRunLog`` (T11)."""

    def record(self, call: ModelCall) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
