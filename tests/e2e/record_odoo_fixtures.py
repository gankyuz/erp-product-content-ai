"""Record tests/fixtures/odoo/*.json from the development Odoo (read only).

    uv run python -m tests.e2e.record_odoo_fixtures

Runs each scenario of tests/integration/odoo/cassette.py through
`OdooProductSource` and keeps what Odoo answered. Needs ODOO_* in .env and the
seed of T02 in Odoo; refuses a non-local Odoo.
"""

from __future__ import annotations

import xmlrpc.client
from typing import Any

from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.infrastructure.odoo import OdooProductSource
from tests.integration.odoo.cassette import SCENARIOS, recording_factory, save


def main() -> None:
    builder = AppBuilder.from_env()
    conn = builder.settings.odoo_connection()
    builder.build_devtools().ensure_local_odoo(conn.url)
    for name, scenario in SCENARIOS.items():
        calls: list[dict[str, Any]] = []
        source = OdooProductSource(
            conn,
            builder.rules.catalog,
            batch_size=scenario.batch_size,
            proxy_factory=recording_factory(xmlrpc.client.ServerProxy, calls),
        )
        products = list(source.fetch(scenario.query))
        path = save(name, scenario, calls)
        print(f"{path}: {len(products)} products, {len(calls)} calls")


if __name__ == "__main__":
    main()
