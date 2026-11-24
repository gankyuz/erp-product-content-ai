"""Stage 1 — extract products from Odoo.  Task: T03."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from erp_product_content_ai.contracts import RawProduct


@dataclass(frozen=True)
class OdooConnection:
    url: str
    db: str
    user: str
    password: str


def fetch_products(
    conn: OdooConnection,
    *,
    only_active: bool = True,
    only_missing_description: bool = False,
    limit: int | None = None,
) -> Iterator[RawProduct]:
    """Read product.template records (and their attribute values) from Odoo.

    Use xmlrpc.client (stdlib). Map Odoo fields to RawProduct; product
    attributes go into RawProduct.attributes as-is (no cleanup here).
    """
    raise NotImplementedError("T03")
