"""Demo review queue (T08): seed catalog -> offline drafts -> policies -> routing, no model."""

from __future__ import annotations

import pytest

from erp_product_content_ai.bootstrap import AppBuilder, DemoQueueReport, ReviewQueue
from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.domain.content import ContentState, FindingSeverity, RejectionReason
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
    # The food catalog (T18): café, mel and chocolate all show up.
    typed = [i.product.attribute("product_type") for i in repo.items.values()]
    types = {str(a.value) for a in typed if a is not None}
    assert types == {"Café", "Mel", "Chocolate"}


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
    repo.save(item.rejected(RejectionReason.GENERIC_TEXT))
    queue.fill_demo_queue(items=6)
    assert sorted(repo.items) == first
    stored = repo.get(item.sku, item.channel)
    assert stored is not None and stored.state == ContentState.PENDING_REVIEW


def test_products_with_blocking_issues_get_no_content() -> None:
    repo = InMemoryContentRepository()
    rules = AppBuilder.for_tests().rules
    demo = DemoQueue(
        rules.catalog, rules.channels, rules.blocked_terms, OfflineGenerator(rules.catalog), repo
    )
    blocked = a_raw_product().with_sku("SEM-MARCA").without("brand").build()
    report = demo.fill([blocked, a_raw_product().build()], items=5)
    assert report.items == 1
    assert repo.get("SEM-MARCA", Channel.SITE) is None


def test_demo_needs_at_least_one_item() -> None:
    queue, _ = _queue()
    with pytest.raises(ValueError, match="at least 1 item"):
        queue.fill_demo_queue(items=0)


PROFILES = ["alimentos", "multicategoria"]


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("channel", list(Channel))
def test_offline_generator_fits_the_channel_limits(channel: Channel, profile: str) -> None:
    rules = AppBuilder.for_tests().rules
    catalog = generate_catalog(rules.catalog, profile=profile)
    generator = OfflineGenerator(rules.catalog, rules.channels)
    for raw in raw_products(catalog)[:40]:
        product = normalize(raw, rules.catalog)
        if not product.ready_for_generation:
            continue
        draft = generator.generate(product, channel)
        report = policies_for(channel).check(product, draft)
        assert [f for f in report.errors if f.check == "lengths"] == [], product.sku


def test_offline_draft_uses_only_the_product_data() -> None:
    product = a_product().build()
    draft = OfflineGenerator(AppBuilder.for_tests().rules.catalog).generate(product, Channel.SITE)
    assert policies_for(Channel.SITE).check(product, draft).findings == []


def _seed_products(count: int = 60, profile: str = "alimentos") -> list[Product]:
    rules = AppBuilder.for_tests().rules
    catalog = generate_catalog(rules.catalog, profile=profile)
    products = [normalize(raw, rules.catalog) for raw in raw_products(catalog)[:count]]
    return [p for p in products if p.ready_for_generation]


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("channel", list(Channel))
def test_offline_draft_of_seed_products_has_no_finding_but_the_nbcal_notice(
    channel: Channel, profile: str
) -> None:
    """Cuts by sentence and word: no false number from a measure cut in half, no
    bullet over the channel, no citation left without its value in the text."""
    rules = AppBuilder.for_tests().rules
    generator = OfflineGenerator(rules.catalog, rules.channels, store_name="Casa Aurora")
    for product in _seed_products(profile=profile):
        draft = generator.generate(product, channel)
        findings = policies_for(channel).check(product, draft).findings
        assert [f for f in findings if f.check != "nbcal_notice"] == [], product.sku


@pytest.mark.parametrize("profile", PROFILES)
def test_offline_text_is_portuguese_with_the_catalog_labels(profile: str) -> None:
    rules = AppBuilder.for_tests().rules
    generator = OfflineGenerator(rules.catalog, rules.channels, store_name="Casa Aurora")
    for product in _seed_products(profile=profile):
        draft = generator.generate(product, Channel.SITE)
        text = draft.all_text()
        assert ".." not in text, product.sku
        for key in rules.catalog.attributes:  # no catalog key ("brand: Aurora") in the text
            assert f"{key}:" not in text, (product.sku, key)
        gtin = product.attribute("gtin")
        if gtin is not None:
            assert str(gtin.value) not in draft.long_description  # a code, not a description
            # in the bullets, last: left out only when the channel has no room for it
            limit = rules.channels.channels[Channel.SITE].bullets_max
            assert f"GTIN: {gtin.value}" in draft.bullets or len(draft.bullets) == limit
            assert "gtin" not in draft.cited_attributes or f"GTIN: {gtin.value}" in draft.bullets
        assert any(b.startswith("Marca: ") for b in draft.bullets)
        assert draft.meta_title.endswith(" | Casa Aurora") or len(draft.meta_title) <= 60
        assert len(draft.meta_description) <= 155
        assert len(draft.short_description.split(". ")) <= 2  # one or two sentences
        assert "\n\n" in draft.long_description  # paragraphs, not a list


def test_offline_text_writes_measures_as_sentences() -> None:
    honey = (
        a_product()
        .named("Mel silvestre 280 g Oliveira do Sul")
        .in_category("alimentos")
        .without_attributes()
        .with_attribute("brand", "Oliveira do Sul")
        .with_attribute("gtin", "7891579315915")
        .with_attribute("shelf_life", "24 meses")
        .with_attribute("net_weight", 280, "g")
        .with_attribute("weight", 310, "g")
        .with_attribute("width", 5.5, "cm")
        .build()
    )
    draft = OfflineGenerator(AppBuilder.for_tests().rules.catalog).generate(honey, Channel.SITE)
    assert draft.long_description == (
        "Mel silvestre 280 g Oliveira do Sul.\n\n"
        "Peso líquido de 280 g. Peso de 310 g. Dimensões: 5,5 cm de largura.\n\n"
        "Validade: 24 meses."
    )
    assert draft.short_description == "Mel silvestre 280 g Oliveira do Sul. Peso líquido de 280 g."
    assert draft.bullets[0] == "Marca: Oliveira do Sul"
    assert draft.bullets[-1] == "GTIN: 7891579315915"
    assert policies_for(Channel.SITE).check(honey, draft).findings == []


def test_offline_generator_is_deterministic() -> None:
    rules = AppBuilder.for_tests().rules
    generator = OfflineGenerator(rules.catalog, rules.channels)
    product = _seed_products(5)[0]
    first, second = (generator.generate(product, Channel.MARKETPLACE) for _ in range(2))
    assert first.model_copy(update={"generated_at": second.generated_at}) == second
