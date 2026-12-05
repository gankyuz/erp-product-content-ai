"""In-memory implementations of the ports (ADR 0009, section 5, "test" column)."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from itertools import islice

from erp_product_content_ai.application import ModelCall, ProductQuery
from erp_product_content_ai.domain.catalog import Product, RawProduct
from erp_product_content_ai.domain.content import (
    ContentDraft,
    ReviewDecision,
    ReviewRecord,
    ValidationFinding,
)
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel, Sku


class InMemoryProductSource:
    """``ProductSource`` over a list; applies the query with ``ProductQuery.matches``."""

    def __init__(self, products: Sequence[RawProduct] = ()) -> None:
        self.products = list(products)
        self.queries: list[ProductQuery] = []

    def fetch(self, query: ProductQuery) -> Iterator[RawProduct]:
        self.queries.append(query)
        return islice((p for p in self.products if query.matches(p)), query.max_products)


class FakeJudge:
    """``FidelityJudge`` that returns the findings it was given, for every draft."""

    def __init__(self, findings: Sequence[ValidationFinding] = ()) -> None:
        self.findings = list(findings)
        self.calls: list[tuple[Sku, Channel]] = []

    def judge(self, product: Product, draft: ContentDraft) -> list[ValidationFinding]:
        self.calls.append((draft.sku, draft.channel))
        return list(self.findings)


class InMemoryContentRepository:
    def __init__(self) -> None:
        self.records: dict[tuple[Sku, Channel], ReviewRecord] = {}

    def save(self, record: ReviewRecord) -> None:
        self.records[(record.sku, record.channel)] = record

    def get(self, sku: Sku, channel: Channel) -> ReviewRecord | None:
        return self.records.get((sku, channel))

    def pending(self) -> list[ReviewRecord]:
        return [r for r in self.records.values() if r.decision == ReviewDecision.PENDING]


class RecordingPublisher:
    """``Publisher`` that writes nothing and records what it was asked to publish."""

    def __init__(self) -> None:
        self.published: list[tuple[ReviewRecord, bool]] = []

    def publish(self, record: ReviewRecord, *, dry_run: bool = True) -> PublishResult:
        self.published.append((record, dry_run))
        return PublishResult(sku=record.sku, channel=record.channel, dry_run=dry_run, success=True)


class InMemoryRunLog:
    def __init__(self) -> None:
        self.calls: list[ModelCall] = []

    def record(self, call: ModelCall) -> None:
        self.calls.append(call)


class FixedClock:
    def __init__(self, now: datetime = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)) -> None:
        self.fixed = now

    def now(self) -> datetime:
        return self.fixed
