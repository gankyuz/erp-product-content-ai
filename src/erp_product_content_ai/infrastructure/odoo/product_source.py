"""Stage 1 — read products from Odoo (read only).  Task: T03."""

from __future__ import annotations

from collections.abc import Iterator

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.domain.catalog import RawProduct
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection


class OdooProductSource:
    """``ProductSource`` over the Odoo 18 external API."""

    def __init__(self, conn: OdooConnection) -> None:
        self.conn = conn

    def fetch(self, query: ProductQuery) -> Iterator[RawProduct]:
        """Read product.template records and their attribute lines from Odoo 18 (R04).

        Translate ``query`` into an Odoo domain with ``OdooDomain``. Use
        xmlrpc.client (stdlib). Map Odoo fields to RawProduct; product attributes
        go into RawProduct.attributes as-is (no cleanup here).
        """
        raise NotImplementedError("T03")
