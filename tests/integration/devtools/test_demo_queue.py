"""Demo review queue (T08): seed catalog -> offline drafts -> policies -> routing, no model."""

from __future__ import annotations

import pytest

from erp_product_content_ai.bootstrap import AppBuilder, DemoQueueReport, ReviewQueue
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.domain.content import ContentState, FindingSeverity
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.devtools.demo_queue import DemoQueue
from erp_product_content_ai.infrastructure.devtools.offline_generator import (
    OFFLINE_MODEL,
    OfflineGenerator,
)
from erp_product_content_ai.infrastructure.devtools.seed import generate_catalog, raw_products
from tests.builders import a_product, a_raw_product, policies_for
from tests.fakes import FixedClock, InMemoryContentRepository

pytest.importorskip("faker")


def _queue() -> tuple[ReviewQueue, InMemoryContentRepository]:
    repo = InMemoryContentRepository()
    queue = (
        AppBuilder.for_tests().with_repository(repo).with_clock(FixedClock()).build_review_queue()
    )
    return queue, repo


@pytest.fixture(scope="module")
def filled() -> tuple[DemoQueueReport, InMemoryContentRepository]:
    queue, repo = _queue()
    return queue.fill_demo_queue(items=24), repo


def test_demo_fills_the_queue_with_items_of_every_channel(
    filled: tuple[DemoQueueReport, InMemoryContentRepository],
) -> None:
    report, repo = filled
    assert report.items == len(repo.items) == 24
    pending = repo.pending()
    assert len(pending) >= 12
    assert {i.channel for i in pending} == set(Channel)
    assert len({i.product.category for i in pending}) >= 5


def test_demo_queue_has_findings_of_both_severities(
    filled: tuple[DemoQueueReport, InMemoryContentRepository],
) -> None:
    report, repo = filled
    severities = {
        (f.check, f.severity) for i in repo.pending() if i.report for f in i.report.findings
    }
    assert ("blocked_terms", FindingSeverity.ERROR) in severities
    assert ("blocked_terms", FindingSeverity.WARNING) in severities
    assert report.with_errors > 0 and report.with_warnings > 0


def test_every_demo_item_went_through_validation_and_routing_without_a_model(
    filled: tuple[DemoQueueReport, InMemoryContentRepository],
) -> None:
    _, repo = filled
    for item in repo.items.values():
        assert item.state in (ContentState.PENDING_REVIEW, ContentState.AUTO_APPROVED)
        assert item.report is not None
        assert item.draft.model == OFFLINE_MODEL
        assert (item.state == ContentState.PENDING_REVIEW) == bool(item.routing_reasons)


def test_running_again_puts_the_same_items_back_undecided() -> None:
    queue, repo = _queue()
    queue.fill_demo_queue(items=6)
    first = sorted(repo.items)
    item = repo.pending()[0]
    repo.save(item.approved())
    queue.fill_demo_queue(items=6)
    assert sorted(repo.items) == first
    stored = repo.get(item.sku, item.channel)
    assert stored is not None and stored.state == ContentState.PENDING_REVIEW


def test_products_with_blocking_issues_get_no_content() -> None:
    repo = InMemoryContentRepository()
    rules = AppBuilder.for_tests().rules
    demo = DemoQueue(rules.catalog, rules.channels, rules.blocked_terms, OfflineGenerator(), repo)
    blocked = a_raw_product().with_sku("SEM-MARCA").without("brand").build()
    report = demo.fill([blocked, a_raw_product().build()], items=5)
    assert report.items == 1
    assert repo.get("SEM-MARCA", Channel.SITE) is None


def test_demo_needs_at_least_one_item() -> None:
    queue, _ = _queue()
    with pytest.raises(ValueError, match="at least 1 item"):
        queue.fill_demo_queue(items=0)


@pytest.mark.parametrize("channel", list(Channel))
def test_offline_generator_fits_the_channel_limits(channel: Channel) -> None:
    rules = AppBuilder.for_tests().rules
    catalog = generate_catalog(rules.catalog, products=200)
    generator = OfflineGenerator(rules.channels)
    for raw in raw_products(catalog)[:40]:
        product = normalize(raw, rules.catalog)
        if not product.ready_for_generation:
            continue
        draft = generator.generate(product, channel)
        report = policies_for(channel).check(product, draft)
        assert [f for f in report.errors if f.check == "lengths"] == [], product.sku


def test_offline_draft_uses_only_the_product_data() -> None:
    product = a_product().build()
    draft = OfflineGenerator().generate(product, Channel.SITE)
    assert policies_for(Channel.SITE).check(product, draft).findings == []
