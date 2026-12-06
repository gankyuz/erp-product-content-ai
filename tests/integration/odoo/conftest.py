"""A fake Odoo 18 for tests: the subset of the product model the catalog writer uses.

Behaviour copied from docs/research/R04-odoo18-produtos-api.md, so tests fail
when the writer breaks an Odoo 18 rule:
- unknown fields are rejected (e.g. `detailed_type`, gone in 18; R04-A2);
- `type` only accepts consu/service/combo (A2);
- attribute values are NOT unique per attribute (A10): duplicates are allowed,
  so only the writer's search-before-create prevents them;
- an attribute line needs at least one value of its own attribute (A11);
- variants are generated on template create from the lines whose attribute is
  not `no_variant` (A8), and `default_code` given to the template goes to the
  variant only when there is exactly one (A6);
- x2many commands arrive as literal 3-element lists after the wire (A27).

For the product source (T03) it also reads like Odoo 18: `product.product`
delegates template fields (`_inherits`, A7) and computes `lst_price` as
`list_price` + the `price_extra` of its PTAVs (A7, A12); archived records are
left out unless the context has `active_test: False`; `search_read` takes
`offset`/`limit`; many2one values read as `[id, display name]`, the full path
for categories (A13); domains support `=`, `!=`, `in` and `child_of`.

`FakeOdoo.proxy` returns an XML-RPC proxy double that marshals every call and
every answer with `xmlrpc.client` and `allow_none=False`, like the real wire
(R04-A28), so `None` or non-marshallable values fail as they would against Odoo.
"""

from __future__ import annotations

import threading
import xmlrpc.client
from collections.abc import Callable, Iterator
from itertools import count, product
from typing import Any
from xmlrpc.server import (
    MultiPathXMLRPCServer,
    SimpleXMLRPCDispatcher,
    SimpleXMLRPCRequestHandler,
)

import pytest

Row = dict[str, Any]

WRITABLE: dict[str, set[str]] = {
    "product.category": {"name", "parent_id"},
    "product.attribute": {"name", "create_variant", "display_type"},
    "product.attribute.value": {"name", "attribute_id"},
    "product.template": {
        "name",
        "categ_id",
        "list_price",
        "type",
        "sale_ok",
        "description_sale",
        "attribute_line_ids",
        "default_code",
        # website_sale (R04-A18, A22): the fields the publisher writes (T09)
        "description_ecommerce",
        "website_description",
        "website_meta_title",
        "website_meta_description",
    },
    "product.product": {"default_code"},
    "res.config.settings": {"group_product_variant"},
}
MANY2ONE = {
    "parent_id": "product.category",
    "categ_id": "product.category",
    "attribute_id": "product.attribute",
    "product_tmpl_id": "product.template",
    "product_attribute_value_id": "product.attribute.value",
    "attribute_line_id": "product.template.attribute.line",
    "default_lang_id": "res.lang",
}
DEFAULTS: dict[str, Any] = {"active": True, "price_extra": 0.0}
ACTIVE_MODELS = {"product.product", "product.template"}


class SimulatedCrash(RuntimeError):
    pass


class FakeOdoo:
    def __init__(self, db: str = "catalogo", login: str = "admin", password: str = "admin"):
        self.db, self.login, self.password = db, login, password
        self.uid = 2
        self.tables: dict[str, dict[int, Row]] = {model: {} for model in WRITABLE}
        self.tables["product.template.attribute.line"] = {}
        self.tables["product.template.attribute.value"] = {}
        # Read-only here: the website and its default language (T09, R04-A24).
        self.tables["res.lang"] = {1: {"code": "en_US", "name": "English (US)"}}
        self.tables["website"] = {1: {"name": "My Website", "default_lang_id": 1}}
        self._ids = count(1)
        self.calls: list[tuple[str, str]] = []
        self.requests: list[tuple[str, str, list[Any], dict[str, Any]]] = []
        self.urls: list[str] = []
        self.crash_when: Callable[[str, str], bool] | None = None
        self.variants_enabled = False

    # -- helpers for assertions ------------------------------------------

    def rows(self, model: str) -> list[Row]:
        return list(self.tables[model].values())

    def sizes(self) -> dict[str, int]:
        """Rows per model, without the settings wizard (a transient model Odoo vacuums)."""
        return {m: len(rows) for m, rows in self.tables.items() if m != "res.config.settings"}

    def variant_skus(self) -> list[str]:
        return [r["default_code"] for r in self.rows("product.product") if r["default_code"]]

    def template_of(self, sku: str) -> Row:
        variant = next(r for r in self.rows("product.product") if r["default_code"] == sku)
        return self.tables["product.template"][variant["product_tmpl_id"]]

    def line_values(self, template: Row) -> dict[str, list[str]]:
        """Attribute name -> value names, as T03 will read them (R04-A11)."""
        out = {}
        for line_id in template["attribute_line_ids"]:
            line = self.tables["product.template.attribute.line"][line_id]
            attr = self.tables["product.attribute"][line["attribute_id"]]
            values = self.tables["product.attribute.value"]
            out[attr["name"]] = [values[v]["name"] for v in line["value_ids"]]
        return out

    # -- XML-RPC services --------------------------------------------------

    def proxy(self, url: str) -> _Proxy:
        self.urls.append(url)
        service = url.rstrip("/").rsplit("/", 1)[-1]
        assert service in {"common", "object"}, url
        return _Proxy(self.common if service == "common" else self.object)

    @property
    def common(self) -> _Common:
        return _Common(self)

    @property
    def object(self) -> _Object:
        return _Object(self)

    # -- ORM subset ----------------------------------------------------------

    def execute(self, model: str, method: str, args: list[Any], kwargs: dict[str, Any]) -> Any:
        self.calls.append((model, method))
        self.requests.append((model, method, args, kwargs))
        if self.crash_when and self.crash_when(model, method):
            raise SimulatedCrash(f"simulated crash on {model}.{method}")
        active_test = (kwargs.get("context") or {}).get("active_test", True)
        kwargs = {k: v for k, v in kwargs.items() if k != "context"}
        if model not in self.tables:
            raise KeyError(f"unknown model {model}")
        if method == "search":
            return self._search(model, args[0], kwargs.get("limit"), active_test=active_test)
        if method == "search_read":
            ids = self._search(
                model, args[0], kwargs.get("limit"), kwargs.get("offset", 0), active_test
            )
            return self._read(model, ids, kwargs.get("fields"))
        if method == "read":
            return self._read(model, args[0], args[1] if len(args) > 1 else kwargs.get("fields"))
        if method == "create":
            return self._create(model, args[0])
        if method == "write":
            return self._write(model, args[0], args[1])
        if method == "execute" and model == "res.config.settings":
            self.variants_enabled = all(
                self.tables[model][i]["group_product_variant"] for i in args[0]
            )
            return {"type": "ir.actions.client", "tag": "reload"}
        raise NotImplementedError(f"{model}.{method}")

    def _get(self, model: str, row: Row, field: str) -> Any:
        """A stored value, or what Odoo 18 computes or delegates for it."""
        if model == "product.category" and field == "complete_name":
            parent = row.get("parent_id")
            own = row["name"]
            if not parent:
                return own
            parent_row = self.tables["product.category"][parent]
            return f"{self._get('product.category', parent_row, 'complete_name')} / {own}"
        if model == "product.product" and field == "lst_price":
            template = self.tables["product.template"][row["product_tmpl_id"]]
            ptavs = self.tables["product.template.attribute.value"]
            extra = sum(
                self._get("product.template.attribute.value", ptavs[p], "price_extra")
                for p in row["product_template_attribute_value_ids"]
            )
            return template["list_price"] + extra
        if model == "product.product" and field not in row and field != "id":
            template = self.tables["product.template"][row["product_tmpl_id"]]
            return self._get("product.template", template, field)  # _inherits (R04-A7)
        return row.get(field, DEFAULTS.get(field, False))

    def _ancestors(self, category_id: int) -> set[int]:
        out = set()
        current: int | bool = category_id
        while current:
            out.add(int(current))
            current = self.tables["product.category"][int(current)].get("parent_id", False)
        return out

    def _match(self, model: str, row: Row, domain: list[list[Any]]) -> bool:
        for field, op, value in domain:
            current = self._get(model, row, field)
            if op == "=" and current != value:
                return False
            if op == "!=" and current == value:
                return False
            if op == "in" and current not in value:
                return False
            if op == "child_of" and not (current and self._ancestors(current) & set(value)):
                return False
            if op not in {"=", "!=", "in", "child_of"}:
                raise NotImplementedError(op)
        return True

    def _search(
        self,
        model: str,
        domain: list[list[Any]],
        limit: int | None,
        offset: int = 0,
        active_test: bool = True,
    ) -> list[int]:
        if active_test and model in ACTIVE_MODELS and not any(c[0] == "active" for c in domain):
            domain = [*domain, ["active", "=", True]]
        ids = [i for i, row in self.tables[model].items() if self._match(model, row, domain)]
        ids = ids[offset:]
        return ids[:limit] if limit else ids

    def _read(self, model: str, ids: list[int], fields: list[str] | None) -> list[Row]:
        out = []
        for i in ids:
            row = self.tables[model][i]
            rec: Row = {"id": i}
            for field in fields or list(row):
                value = self._get(model, row, field)
                if field in MANY2ONE and value:
                    target = MANY2ONE[field]
                    name = (
                        self._get(target, self.tables[target][value], "complete_name")
                        if target == "product.category"
                        else self.tables[target][value].get("name", str(value))
                    )
                    value = [value, name]
                rec[field] = value
            out.append(rec)
        return out

    def _new(self, model: str, row: Row) -> int:
        new_id = next(self._ids)
        self.tables[model][new_id] = row
        return new_id

    def _check_fields(self, model: str, vals: Row) -> None:
        unknown = set(vals) - WRITABLE[model]
        if unknown:
            raise ValueError(f"Invalid field {sorted(unknown)} on model {model!r}")

    def _create(self, model: str, vals: Row) -> int:
        assert isinstance(vals, dict), "create expects one dict here"
        self._check_fields(model, vals)
        if model == "product.template":
            return self._create_template(vals)
        if model == "product.attribute":
            vals = {"create_variant": "always", **vals}
        if model == "product.category":
            vals = {"parent_id": False, **vals}
        if model == "res.config.settings":
            vals = {"group_product_variant": False, **vals}
        return self._new(model, dict(vals))

    def _create_template(self, vals: Row) -> int:
        if vals.get("type", "consu") not in {"consu", "service", "combo"}:
            raise ValueError(f"Wrong value for product.template.type: {vals['type']!r}")
        commands = vals.get("attribute_line_ids", [])
        tmpl = {k: v for k, v in vals.items() if k not in {"attribute_line_ids", "default_code"}}
        tmpl.setdefault("description_sale", False)
        tmpl["attribute_line_ids"] = []
        tmpl_id = self._new("product.template", tmpl)

        variant_ptavs: list[list[int]] = []
        for cmd in commands:
            assert list(cmd[:2]) == [0, 0], f"only (0, 0, vals) is supported: {cmd}"
            line_vals = cmd[2]
            attr_id = line_vals["attribute_id"]
            value_ids = [i for c in line_vals["value_ids"] for i in c[2] if c[0] == 6]
            values = self.tables["product.attribute.value"]
            if not value_ids or any(values[v]["attribute_id"] != attr_id for v in value_ids):
                raise ValueError("an attribute line needs values of its own attribute (R04-A11)")
            line_id = self._new(
                "product.template.attribute.line",
                {"product_tmpl_id": tmpl_id, "attribute_id": attr_id, "value_ids": value_ids},
            )
            tmpl["attribute_line_ids"].append(line_id)
            ptavs = [
                self._new(
                    "product.template.attribute.value",
                    {"attribute_line_id": line_id, "product_attribute_value_id": v},
                )
                for v in value_ids
            ]
            if self.tables["product.attribute"][attr_id]["create_variant"] != "no_variant":
                variant_ptavs.append(ptavs)

        combos = list(product(*variant_ptavs))
        for combo in combos:
            code = vals.get("default_code", False) if len(combos) == 1 else False
            self._new(
                "product.product",
                {
                    "product_tmpl_id": tmpl_id,
                    "default_code": code,
                    "product_template_attribute_value_ids": list(combo),
                },
            )
        return tmpl_id

    def _write(self, model: str, ids: list[int], vals: Row) -> bool:
        self._check_fields(model, vals)
        for i in ids:
            self.tables[model][i].update(vals)
        return True


class _Common:
    def __init__(self, odoo: FakeOdoo) -> None:
        self._odoo = odoo

    def version(self) -> Row:
        return {"server_version": "18.0", "server_serie": "18.0", "protocol_version": 1}

    def authenticate(self, db: str, login: str, password: str, _env: Row) -> int | bool:
        o = self._odoo
        return o.uid if (db, login, password) == (o.db, o.login, o.password) else False


class _Object:
    def __init__(self, odoo: FakeOdoo) -> None:
        self._odoo = odoo

    def execute_kw(
        self,
        db: str,
        uid: int,
        password: str,
        model: str,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        o = self._odoo
        if (db, uid, password) != (o.db, o.uid, o.password):
            raise PermissionError("Access Denied")
        return o.execute(model, method, args, kwargs or {})


class _Proxy:
    """In-process stand-in for `xmlrpc.client.ServerProxy` that still marshals."""

    def __init__(self, service: object) -> None:
        self._service = service

    def __getattr__(self, name: str) -> Callable[..., Any]:
        def call(*params: Any) -> Any:
            request = xmlrpc.client.dumps(params, methodname=name, allow_none=False)
            wire_params, _ = xmlrpc.client.loads(request)
            try:
                result = getattr(self._service, name)(*wire_params)
            except Exception as exc:  # Odoo answers every server error with a Fault
                raise xmlrpc.client.Fault(1, f"{type(exc).__name__}: {exc}") from exc
            response = xmlrpc.client.dumps((result,), methodresponse=True, allow_none=False)
            return xmlrpc.client.loads(response)[0][0]

        return call


@pytest.fixture
def odoo() -> FakeOdoo:
    return FakeOdoo()


@pytest.fixture
def xmlrpc_server(odoo: FakeOdoo) -> Iterator[str]:
    """A real XML-RPC server on 127.0.0.1 serving the fake Odoo; yields its base URL."""

    class Handler(SimpleXMLRPCRequestHandler):
        rpc_paths = ("/xmlrpc/2/common", "/xmlrpc/2/object")

    server = MultiPathXMLRPCServer(
        ("127.0.0.1", 0), requestHandler=Handler, logRequests=False, allow_none=False
    )
    for path, service in (("/xmlrpc/2/common", odoo.common), ("/xmlrpc/2/object", odoo.object)):
        dispatcher = SimpleXMLRPCDispatcher(allow_none=False, encoding="utf-8")
        dispatcher.register_instance(service)
        server.add_dispatcher(path, dispatcher)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
