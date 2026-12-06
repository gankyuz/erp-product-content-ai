"""Publish approved content to the ERP (stage 7, RN-07).  Task: T09.

Dry run by default; a real write needs ``for_real()`` explicitly, and the
publisher leaves an audit log (before/after). Only auto-approved, approved or
edited content (``ContentItem.publishable``), and only the ``site`` channel:
the e-commerce fields of ADR 0004 are the only content fields in the ERP, so
marketplace and e-mail content has no destination there. It is left as it is,
with a warning in the report.

    report = (
        app.publish_approved()
        .only_sku("COZ-0001")  # optional
        .for_real()  # without it: dry run, nothing written
        .execute()
    )

Which items: the ``ContentRepository`` port has no listing of publishable
items (only ``get(sku, channel)`` and ``pending()``), so the SKUs come from the
``ProductSource`` (every product, archived included) or from ``only_sku()``,
and each one is looked up in the repository. A listing method on the port
would avoid reading the catalog; changing the port needs an ADR.

A failure on one item (refused by the publisher, or an exception) is recorded
in the report and the others go on. Only a successful real write moves the
item to PUBLISHED (``ContentItem.published``) and saves it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Self

from erp_product_content_ai.application.ports import ContentRepository, ProductSource, Publisher
from erp_product_content_ai.application.queries import ProductQuery
from erp_product_content_ai.domain.content import ContentItem
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel, Sku

ERP_CHANNELS = frozenset({Channel.SITE})  # ADR 0004: only the site has fields in Odoo


@dataclass(frozen=True)
class PublishReport:
    """What one execution did. In a dry run, ``ready`` are the items that would be written."""

    dry_run: bool
    results: tuple[PublishResult, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def published(self) -> tuple[PublishResult, ...]:
        return tuple(r for r in self.results if r.success and not r.dry_run)

    @property
    def ready(self) -> tuple[PublishResult, ...]:
        return tuple(r for r in self.results if r.success and r.dry_run)

    @property
    def failed(self) -> tuple[PublishResult, ...]:
        return tuple(r for r in self.results if not r.success)

    def summary(self) -> str:
        done = (
            f"{len(self.ready)} ready (dry run, nothing written)"
            if self.dry_run
            else f"{len(self.published)} published"
        )
        return f"{done}, {len(self.failed)} failed, {len(self.warnings)} warning(s)"


@dataclass(frozen=True)
class PublishApproved:
    """The use case with its ports. ``run()`` starts the fluent configuration."""

    repository: ContentRepository
    publisher: Publisher
    products: ProductSource

    def run(self) -> PublishApprovedRun:
        return PublishApprovedRun(use_case=self)


@dataclass(frozen=True)
class PublishApprovedRun:
    """Immutable configuration of one execution; ``execute()`` is the final operation."""

    use_case: PublishApproved
    dry_run: bool = True  # RN-07
    skus: tuple[Sku, ...] = ()  # empty: every product of the source

    def only_sku(self, sku: Sku) -> Self:
        if not sku or not sku.strip():
            raise ValueError("only_sku() needs a non-empty SKU")
        return replace(self, skus=(Sku(sku.strip()),))

    def for_real(self) -> Self:
        """RN-07: really write to the ERP. Without it the execution is a dry run."""
        return replace(self, dry_run=False)

    def execute(self) -> PublishReport:
        results: list[PublishResult] = []
        warnings: list[str] = []
        for sku in self._candidate_skus():
            for channel in Channel:
                item = self.use_case.repository.get(sku, channel)
                if item is None or item.publishable is None:
                    if self.skus and channel == Channel.SITE:
                        state = "no content" if item is None else f"state {item.state.value}"
                        warnings.append(f"{sku}/site: nothing to publish ({state})")
                    continue
                if channel not in ERP_CHANNELS:
                    warnings.append(
                        f"{sku}/{channel.value}: approved, but the ERP has no field for this "
                        "channel (ADR 0004); left as it is"
                    )
                    continue
                results.append(self._publish(item))
        return PublishReport(dry_run=self.dry_run, results=tuple(results), warnings=tuple(warnings))

    def _candidate_skus(self) -> list[Sku]:
        if self.skus:
            return list(self.skus)
        fetched = self.use_case.products.fetch(ProductQuery.all())
        return list(dict.fromkeys(Sku(p.sku.strip()) for p in fetched))

    def _publish(self, item: ContentItem) -> PublishResult:
        try:
            result = self.use_case.publisher.publish(item, dry_run=self.dry_run)
        except Exception as exc:  # one item's failure does not stop the others
            return self._failure(item, f"{type(exc).__name__}: {exc}")
        if not result.success or result.dry_run:
            return result
        try:
            self.use_case.repository.save(item.published(result))
        except Exception as exc:
            return self._failure(
                item,
                f"written to the ERP, but not recorded as published "
                f"({type(exc).__name__}: {exc}); see the audit log",
            )
        return result

    def _failure(self, item: ContentItem, error: str) -> PublishResult:
        return PublishResult(
            sku=item.sku, channel=item.channel, dry_run=self.dry_run, success=False, error=error
        )
