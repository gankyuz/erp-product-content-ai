"""Stage 7 — write approved content back to Odoo.  Task: T09.

RN-07: dry-run by default. The only writer of generated content to the ERP.
Writes only the e-commerce fields of ADR 0004 (``domain.publishing``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from erp_product_content_ai.domain.content import ReviewRecord
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings


class OdooPublisher:
    """``Publisher`` over the Odoo 18 external API."""

    def __init__(self, conn: OdooConnection) -> None:
        self.conn = conn

    @classmethod
    def from_settings(cls, settings: Settings) -> OdooPublisher:
        return cls(settings.odoo_connection())

    def publish(self, record: ReviewRecord, *, dry_run: bool = True) -> PublishResult:
        """Publish record.publishable to Odoo.

        - Read current values first (PublishResult.before).
        - If dry_run, return the diff without writing.
        - Otherwise write, then append the result to data/runs/audit.jsonl.
        - Refuse records whose `publishable` is None.
        - Write only the e-commerce fields from ADR 0004; never `description_sale`.
        """
        raise NotImplementedError("T09")
