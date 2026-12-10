"""Demo review queue (``erp-content review demo-queue``): try the review page without a model.

Takes products (the seed catalog, given by the bootstrap), normalizes them,
writes drafts with the ``OfflineGenerator`` (no model call, no tokens),
validates each draft with the standard policies of its channel and routes it
(RN-05, RN-06), exactly through the ``ContentItem`` transitions. Every item is
saved; the ones routed to a human form the queue.

To show findings of both severities, some drafts get a sentence appended
(``INJECTED``): one with a blocked term of severity ``error`` and one with a
term of severity ``warning`` (config/blocked_terms.yaml, R02-P3 and P12).
The fidelity judge and the repair (T11) are not part of the demo.

Products are picked round-robin across categories (one variant per product
name), and channels rotate site, marketplace, email, so the queue shows a bit
of everything. Saving is by SKU and channel: running it again puts the same
items back in the queue, undecided.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from erp_product_content_ai.application import ContentGenerator, ContentRepository
from erp_product_content_ai.domain.catalog import CatalogRules, Product, RawProduct
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ContentItem,
    ContentState,
)
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.devtools.offline_generator import append_to_long

DEFAULT_ITEMS = 24
CHANNELS = (Channel.SITE, Channel.MARKETPLACE, Channel.EMAIL)
# Appended to the long description of every 4th draft (positions 1 and 2 of 4).
INJECTED = (
    "",
    "Produto 100% seguro.",  # blocked term, severity error (R02-P3)
    "O melhor do mercado.",  # blocked term, severity warning (R02-P12)
    "",
)


@dataclass(frozen=True)
class DemoQueueReport:
    items: int
    by_state: dict[ContentState, int]
    with_errors: int  # pending items whose report has an error
    with_warnings: int  # pending items whose report has a warning (and no error)


@dataclass(frozen=True)
class DemoQueue:
    catalog_rules: CatalogRules
    channel_rules: ChannelRules
    blocked_terms: BlockedTerms
    generator: ContentGenerator
    repository: ContentRepository

    def fill(
        self, products: Iterable[RawProduct], *, items: int = DEFAULT_ITEMS
    ) -> DemoQueueReport:
        if items < 1:
            raise ValueError(f"the demo queue needs at least 1 item, got {items}")
        chosen = _pick(_ready(products, self.catalog_rules), items)
        saved = [self._item(product, i) for i, product in enumerate(chosen)]
        for item in saved:
            self.repository.save(item)
        pending = [i for i in saved if i.state == ContentState.PENDING_REVIEW]
        return DemoQueueReport(
            items=len(saved),
            by_state=dict(Counter(i.state for i in saved)),
            with_errors=sum(1 for i in pending if i.report and i.report.errors),
            with_warnings=sum(
                1 for i in pending if i.report and i.report.warnings and not i.report.errors
            ),
        )

    def _item(self, product: Product, position: int) -> ContentItem:
        channel = CHANNELS[position % len(CHANNELS)]
        draft = self.generator.generate(product, channel)
        limit = self.channel_rules.channels[channel].long_description_max
        draft = append_to_long(draft, INJECTED[position % len(INJECTED)], limit)
        policies = PolicySet.standard_for(channel, self.channel_rules, self.blocked_terms)
        return (
            ContentItem.generated(product, draft)
            .validated(policies.check(product, draft))
            .routed(self.channel_rules.review)
        )


def _ready(products: Iterable[RawProduct], catalog: CatalogRules) -> list[Product]:
    """Normalized products that may get content (RN-01), one variant per product name."""
    seen: set[str] = set()
    out = []
    for raw in products:
        product = normalize(raw, catalog)
        if product.ready_for_generation and product.name not in seen:
            seen.add(product.name)
            out.append(product)
    return out


def _pick(products: list[Product], items: int) -> list[Product]:
    by_category: dict[str, list[Product]] = defaultdict(list)
    for product in products:
        by_category[product.category].append(product)
    queues = [by_category[c] for c in sorted(by_category)]
    chosen: list[Product] = []
    while len(chosen) < items and any(queues):
        for queue in queues:
            if queue and len(chosen) < items:
                chosen.append(queue.pop(0))
    return chosen
