"""Against the real development Odoo (docker compose). Skipped by default; run with
`uv run pytest -m odoo` after `erp-content seed`. Read only: nothing is written.
"""

from __future__ import annotations

import pytest

from erp_product_content_ai.bootstrap import AppBuilder, MissingSettingError
from erp_product_content_ai.infrastructure.odoo import OdooRpc

pytest.importorskip("faker")

pytestmark = pytest.mark.odoo


def test_every_seed_sku_is_in_the_development_odoo() -> None:
    tools = AppBuilder.from_env().build_devtools()
    try:
        conn = tools.odoo_connection()
    except MissingSettingError as exc:
        pytest.skip(str(exc))
    tools.ensure_local_odoo(conn.url)
    catalog = tools.catalog_seeder().generate(products=300)
    skus = [sku for template in catalog.templates for sku in template.skus]

    rows = OdooRpc(conn).call(
        "product.product",
        "search_read",
        [[["default_code", "in", skus]]],
        {"fields": ["default_code"], "context": {"active_test": False}},
    )
    assert sorted({r["default_code"] for r in rows}) == sorted(skus)
