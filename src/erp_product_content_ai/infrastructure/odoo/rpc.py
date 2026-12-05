"""Authenticated XML-RPC access to Odoo 18 (R04-A25, A28), shared by the Odoo adapters.

One place for the wire protocol, so a later move to the JSON-2 API (R04-A34)
touches only this module.
"""

from __future__ import annotations

import xmlrpc.client
from collections.abc import Callable
from typing import Any, Protocol

from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection

ProxyFactory = Callable[[str], Any]
"""Builds an XML-RPC proxy for an endpoint URL (default: `xmlrpc.client.ServerProxy`)."""


class OdooLoginError(RuntimeError):
    """Odoo refused the user and password (or API key) of the connection."""


class RpcCaller(Protocol):
    def call(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any: ...


class OdooRpc:
    """Authenticated `execute_kw` caller (R04-A25). Logs in when created."""

    def __init__(self, conn: OdooConnection, proxy_factory: ProxyFactory | None = None) -> None:
        factory: ProxyFactory = proxy_factory or xmlrpc.client.ServerProxy
        base = conn.url.rstrip("/")
        uid = factory(f"{base}/xmlrpc/2/common").authenticate(conn.db, conn.user, conn.password, {})
        if not uid:
            raise OdooLoginError(f"Odoo refused the login of {conn.user!r} on {conn.db!r}")
        self._conn = conn
        self._uid = int(uid)
        self._models = factory(f"{base}/xmlrpc/2/object")

    def call(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any:
        return self._models.execute_kw(
            self._conn.db, self._uid, self._conn.password, model, method, args, kwargs or {}
        )
