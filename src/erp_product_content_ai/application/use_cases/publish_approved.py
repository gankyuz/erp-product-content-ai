"""Publish approved content to the ERP (stage 7, RN-07).  Task: T09.

Dry run by default; a real write needs ``dry_run=False`` explicitly and leaves
an audit log (before/after). Only approved, edited or auto-approved content.
"""

from __future__ import annotations

from dataclasses import dataclass

from erp_product_content_ai.application.ports import ContentRepository, Publisher
from erp_product_content_ai.domain.publishing import PublishResult


@dataclass(frozen=True)
class PublishApproved:
    repository: ContentRepository
    publisher: Publisher

    def execute(self, *, dry_run: bool = True) -> list[PublishResult]:
        raise NotImplementedError("T09")
