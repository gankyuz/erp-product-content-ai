"""Stage 1 — extract products from Odoo (read only).  Task: T03."""

from __future__ import annotations

from collections.abc import Iterator

from erp_product_content_ai.domain.catalog import RawProduct
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection


def fetch_products(
    conn: OdooConnection,
    *,
    only_active: bool = True,
    only_missing_description: bool = False,
    limit: int | None = None,
) -> Iterator[RawProduct]:
    """Read product.template records and their attribute lines from Odoo 18 (R04).

    Use xmlrpc.client (stdlib). Map Odoo fields to RawProduct; product
    attributes go into RawProduct.attributes as-is (no cleanup here).
    """
    raise NotImplementedError("T03")
