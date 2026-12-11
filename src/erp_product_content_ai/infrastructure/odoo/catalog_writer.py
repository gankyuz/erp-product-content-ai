"""Write a synthetic catalog into a *development* Odoo 18 over XML-RPC.  Task: T02.

This is the seed's only way into Odoo (ADR 0007, update of 2026-11-25). It is
not a publishing path: approved content goes through `publish.py` (RN-07).

Odoo 18 rules followed here (docs/research/R04-odoo18-produtos-api.md):
- `type='consu'`; no `detailed_type` and no `is_storable`, which needs `stock`
  (A2, A3, A19).
- Attributes go in attribute lines on the template; variant-creating attributes
  use `create_variant='always'`, descriptive ones `no_variant` (A8, A9, A11).
- `product.attribute.value` has no unique (name, attribute) constraint in 18, so
  every value is searched before it is created (A10).
- With several variants the template has no SKU: `default_code` is written on
  each `product.product` after the template is created (A6, A7).
- x2many commands are literal tuples over RPC (A27).
- Idempotency is by SKU: `default_code` is not unique in Odoo (A7), so a product
  whose SKUs already exist is skipped, and a run interrupted between creating a
  template and naming its variants is resumed instead of duplicated.

Localization of the development Odoo (T20, `localize_odoo`): Brazilian
Portuguese and reais, so the site shows the published text (ADR 0004) and the
prices the way the store will. Every step reads first and writes only what
differs, so a second run changes nothing and a database that already has the
catalog is kept:
- the `pt_BR` language is installed with the `base.language.install` wizard
  (the RPC cannot call `res.lang._activate_lang`, R04-A30) and made the only
  language and the default of the websites (with `en_US` still offered, a
  browser that had visited a page in English, such as the back-office login,
  got the store in English); the logged-in user reads the back office in
  `pt_BR` too. `en_US` stays active in Odoo: with `pt_BR` as the site
  language, a translatable field with only an `en_US` value is shown with it
  (Odoo falls back to `en_US`), and the publisher writes `pt_BR` from now on
  (R04-A24);
- the BRL currency is activated and made the currency of the websites'
  companies and of their active pricelists. Odoo refuses to change the
  currency of a company that already has journal items; then the report says
  so and the company keeps its currency (the catalog has no sales).

Safety: refuses any Odoo that is not on localhost/127.0.0.1 unless the caller
passes `allow_remote=True` explicitly.
"""

from __future__ import annotations

import logging
import xmlrpc.client
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit

from erp_product_content_ai.infrastructure.odoo.catalog_spec import AttributeLine, TemplateSpec
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection
from erp_product_content_ai.infrastructure.odoo.rpc import (
    OdooLoginError,
    OdooRpc,
    ProxyFactory,
    RpcCaller,
)

log = logging.getLogger(__name__)

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})


class RemoteOdooRefusedError(RuntimeError):
    """The target Odoo is not local and the caller did not allow it explicitly."""


class CatalogWriteError(RuntimeError):
    """Odoo is in a state the writer cannot reconcile with the catalog."""


def ensure_local_odoo(url: str, *, allow_remote: bool = False) -> None:
    """Refuse to touch an Odoo outside this machine unless explicitly allowed."""
    host = (urlsplit(url).hostname or "").lower()
    if not host:
        raise RemoteOdooRefusedError(f"ODOO_URL has no host: {url!r}")
    if host not in LOCAL_HOSTS and not allow_remote:
        raise RemoteOdooRefusedError(
            f"refusing to seed {host!r}: the catalog writer only targets a development "
            f"Odoo on {sorted(LOCAL_HOSTS)}; pass allow_remote=True (--allow-remote) "
            "if this really is a disposable instance"
        )


class TemplateOutcome(StrEnum):
    CREATED = "created"
    RESUMED = "resumed"  # template existed (interrupted run); missing SKUs were written
    SKIPPED = "skipped"  # every SKU already in Odoo


@dataclass
class CatalogWriteReport:
    created: int = 0
    resumed: int = 0
    skipped: int = 0
    variant_skus_written: int = 0
    categories_created: int = 0
    attributes_created: int = 0
    values_created: int = 0
    warnings: list[str] = field(default_factory=list)


class CatalogWriter:
    """Writes `TemplateSpec`s through an `RpcCaller`, reusing what already exists."""

    def __init__(self, rpc: RpcCaller) -> None:
        self._rpc = rpc
        self._categories: dict[str, int] = {}
        self._attributes: dict[str, int] = {}
        self._values: dict[tuple[int, str], int] = {}
        self.report = CatalogWriteReport()

    # -- public API -------------------------------------------------------

    def enable_variants(self) -> None:
        """Turn on the "Variants" setting so reviewers see attributes in the form (R04-A15)."""
        settings = self._rpc.call(
            "res.config.settings", "create", [{"group_product_variant": True}]
        )
        self._rpc.call("res.config.settings", "execute", [[settings]])

    def write(self, templates: Iterable[TemplateSpec]) -> CatalogWriteReport:
        for i, spec in enumerate(templates, start=1):
            outcome = self.write_template(spec)
            if outcome is TemplateOutcome.CREATED:
                self.report.created += 1
            elif outcome is TemplateOutcome.RESUMED:
                self.report.resumed += 1
            else:
                self.report.skipped += 1
            if i % 50 == 0:
                log.info("catalog writer: %d templates processed", i)
        return self.report

    def write_template(self, spec: TemplateSpec) -> TemplateOutcome:
        existing = self._rpc.call(
            "product.product",
            "search_read",
            [[["default_code", "in", spec.skus]]],
            {"fields": ["default_code", "product_tmpl_id"], "context": {"active_test": False}},
        )
        found = {row["default_code"]: row["product_tmpl_id"][0] for row in existing}
        if set(found) == set(spec.skus):
            return TemplateOutcome.SKIPPED

        categ_id = self._category(spec.category)
        values = self._resolve_lines(spec.attribute_lines)

        templates = set(found.values())
        if len(templates) > 1:
            raise CatalogWriteError(f"SKUs of {spec.name!r} are spread over {sorted(templates)}")
        tmpl_id = templates.pop() if templates else self._unfinished_template(spec, categ_id)
        outcome = TemplateOutcome.RESUMED
        if tmpl_id is None:
            tmpl_id = self._create_template(spec, categ_id, values)
            outcome = TemplateOutcome.CREATED
        self._assign_skus(tmpl_id, spec, values)
        return outcome

    # -- lookups (search before create) -------------------------------------

    def _search_one(self, model: str, domain: list[Any]) -> int | None:
        ids = self._rpc.call(model, "search", [domain], {"limit": 1})
        return int(ids[0]) if ids else None

    def _category(self, name: str) -> int:
        if name not in self._categories:
            domain = [["name", "=", name], ["parent_id", "=", False]]
            categ_id = self._search_one("product.category", domain)
            if categ_id is None:
                categ_id = int(self._rpc.call("product.category", "create", [{"name": name}]))
                self.report.categories_created += 1
            self._categories[name] = categ_id
        return self._categories[name]

    def _attribute(self, name: str, creates_variants: bool) -> int:
        wanted = "always" if creates_variants else "no_variant"
        if name not in self._attributes:
            rows = self._rpc.call(
                "product.attribute",
                "search_read",
                [[["name", "=", name]]],
                {"fields": ["create_variant"], "limit": 1},
            )
            if rows:
                if rows[0]["create_variant"] != wanted:
                    # R04-A9: create_variant cannot change once the attribute is used.
                    raise CatalogWriteError(
                        f"attribute {name!r} exists with create_variant="
                        f"{rows[0]['create_variant']!r}, the catalog needs {wanted!r}"
                    )
                attr_id = int(rows[0]["id"])
            else:
                attr_id = int(
                    self._rpc.call(
                        "product.attribute", "create", [{"name": name, "create_variant": wanted}]
                    )
                )
                self.report.attributes_created += 1
            self._attributes[name] = attr_id
        return self._attributes[name]

    def _value(self, attr_id: int, name: str) -> int:
        key = (attr_id, name)
        if key not in self._values:
            domain = [["attribute_id", "=", attr_id], ["name", "=", name]]
            value_id = self._search_one("product.attribute.value", domain)
            if value_id is None:  # R04-A10: Odoo 18 would happily duplicate it
                value_id = int(
                    self._rpc.call(
                        "product.attribute.value",
                        "create",
                        [{"name": name, "attribute_id": attr_id}],
                    )
                )
                self.report.values_created += 1
            self._values[key] = value_id
        return self._values[key]

    def _resolve_lines(
        self, lines: Iterable[AttributeLine]
    ) -> dict[str, tuple[int, dict[str, int]]]:
        """Attribute name -> (attribute id, value name -> value id)."""
        resolved = {}
        for line in lines:
            attr_id = self._attribute(line.attribute, line.creates_variants)
            resolved[line.attribute] = (attr_id, {v: self._value(attr_id, v) for v in line.values})
        return resolved

    # -- templates and variants -------------------------------------------

    def _unfinished_template(self, spec: TemplateSpec, categ_id: int) -> int | None:
        """Template left by an interrupted run: same name and category, no SKU on any variant."""
        candidates = self._rpc.call(
            "product.template",
            "search",
            [[["name", "=", spec.name], ["categ_id", "=", categ_id]]],
        )
        for tmpl_id in candidates:
            codes = self._rpc.call(
                "product.product",
                "search_read",
                [[["product_tmpl_id", "=", tmpl_id]]],
                {"fields": ["default_code"]},
            )
            if codes and not any(row["default_code"] for row in codes):
                return int(tmpl_id)
        return None

    def _create_template(
        self,
        spec: TemplateSpec,
        categ_id: int,
        values: dict[str, tuple[int, dict[str, int]]],
    ) -> int:
        vals: dict[str, Any] = {
            "name": spec.name,
            "categ_id": categ_id,
            "list_price": spec.list_price,
            "type": "consu",  # R04-A2
            "sale_ok": True,
            "attribute_line_ids": [
                (0, 0, {"attribute_id": attr_id, "value_ids": [(6, 0, list(ids.values()))]})
                for attr_id, ids in values.values()
            ],
        }
        if spec.description_sale:
            vals["description_sale"] = spec.description_sale
        if len(spec.variants) == 1:
            vals["default_code"] = spec.variants[0].sku  # R04-A6: goes to the single variant
        return int(self._rpc.call("product.template", "create", [vals]))

    def _assign_skus(
        self,
        tmpl_id: int,
        spec: TemplateSpec,
        values: dict[str, tuple[int, dict[str, int]]],
    ) -> None:
        variants = self._rpc.call(
            "product.product",
            "search_read",
            [[["product_tmpl_id", "=", tmpl_id]]],
            {"fields": ["default_code", "product_template_attribute_value_ids"]},
        )
        ptav_ids = sorted({p for v in variants for p in v["product_template_attribute_value_ids"]})
        ptav_value: dict[int, int] = {}
        if ptav_ids:
            rows = self._rpc.call(
                "product.template.attribute.value",
                "read",
                [ptav_ids],
                {"fields": ["product_attribute_value_id"]},
            )
            ptav_value = {row["id"]: row["product_attribute_value_id"][0] for row in rows}

        sku_by_combination = {
            frozenset(values[attr][1][val] for attr, val in v.combination.items()): v.sku
            for v in spec.variants
        }
        if len(variants) != len(sku_by_combination):
            raise CatalogWriteError(
                f"template {tmpl_id} ({spec.name!r}) has {len(variants)} variants in Odoo, "
                f"the catalog expects {len(sku_by_combination)}"
            )
        for variant in variants:
            ptavs = variant["product_template_attribute_value_ids"]
            combo = frozenset(ptav_value[p] for p in ptavs)
            sku = sku_by_combination.get(combo)
            if sku is None:
                raise CatalogWriteError(
                    f"variant {variant['id']} of {spec.name!r} matches no SKU of the catalog"
                )
            if variant["default_code"] != sku:
                self._rpc.call("product.product", "write", [[variant["id"]], {"default_code": sku}])
                self.report.variant_skus_written += 1


def write_catalog(
    conn: OdooConnection,
    templates: Iterable[TemplateSpec],
    *,
    allow_remote: bool = False,
    enable_variants: bool = True,
    proxy_factory: ProxyFactory | None = None,
) -> CatalogWriteReport:
    """Write the catalog to the Odoo in `conn`; safe to run again (idempotent by SKU)."""
    ensure_local_odoo(conn.url, allow_remote=allow_remote)
    try:
        rpc = OdooRpc(conn, proxy_factory)
    except OdooLoginError as exc:
        raise CatalogWriteError(str(exc)) from exc
    writer = CatalogWriter(rpc)
    if enable_variants:
        try:
            writer.enable_variants()
        except xmlrpc.client.Fault as exc:  # convenience for the UI only; the API works anyway
            writer.report.warnings.append(f"could not enable the Variants setting: {exc}")
    return writer.write(templates)


# --- localization of the development Odoo (T20) ------------------------------------------

DEV_LANGUAGE = "pt_BR"  # ADR 0004: the site, and the published text, in Brazilian Portuguese
DEV_CURRENCY = "BRL"


@dataclass
class LocalizationReport:
    """What `localize_odoo` changed; empty `changes` means it was already localized."""

    changes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class OdooLocalizer:
    """Puts a development Odoo in `pt_BR` and BRL through an `RpcCaller`; idempotent."""

    def __init__(self, rpc: RpcCaller, *, login: str) -> None:
        self._rpc = rpc
        self._login = login
        self.report = LocalizationReport()

    def localize(self) -> LocalizationReport:
        websites = self._rpc.call(
            "website",
            "search_read",
            [[]],
            {"fields": ["name", "default_lang_id", "language_ids", "company_id"]},
        )
        lang_id = self._language([int(w["id"]) for w in websites])
        self._websites(websites, lang_id)
        self._user_language()
        currency_id = self._currency()
        companies = sorted({int(w["company_id"][0]) for w in websites if w["company_id"]})
        for company_id in companies:
            self._company_currency(company_id, currency_id)
        self._pricelists(companies, currency_id)
        return self.report

    # -- language -------------------------------------------------------------

    def _language(self, website_ids: list[int]) -> int:
        rows = self._rpc.call(
            "res.lang",
            "search_read",
            [[["code", "=", DEV_LANGUAGE]]],
            {"fields": ["active"], "context": {"active_test": False}},
        )
        if not rows:
            raise CatalogWriteError(f"Odoo has no {DEV_LANGUAGE} language to install")
        lang_id = int(rows[0]["id"])
        if not rows[0]["active"]:
            wizard = self._rpc.call(
                "base.language.install",
                "create",
                [{"lang_ids": [(6, 0, [lang_id])], "website_ids": [(6, 0, website_ids)]}],
            )
            self._rpc.call("base.language.install", "lang_install", [[wizard]])
            self.report.changes.append(f"language {DEV_LANGUAGE} installed")
        return lang_id

    def _websites(self, websites: list[dict[str, Any]], lang_id: int) -> None:
        for site in websites:
            values: dict[str, Any] = {}
            if site["language_ids"] != [lang_id]:  # the store speaks pt_BR only
                values["language_ids"] = [(6, 0, [lang_id])]
            if not site["default_lang_id"] or site["default_lang_id"][0] != lang_id:
                values["default_lang_id"] = lang_id
            if values:
                self._rpc.call("website", "write", [[site["id"]], values])
                self.report.changes.append(
                    f"website {site['name']!r}: only language and default {DEV_LANGUAGE}"
                )

    def _user_language(self) -> None:
        users = self._rpc.call(
            "res.users", "search_read", [[["login", "=", self._login]]], {"fields": ["lang"]}
        )
        for user in users:
            if user["lang"] != DEV_LANGUAGE:
                self._rpc.call("res.users", "write", [[user["id"]], {"lang": DEV_LANGUAGE}])
                self.report.changes.append(f"user {self._login!r}: language {DEV_LANGUAGE}")

    # -- currency -------------------------------------------------------------

    def _currency(self) -> int:
        rows = self._rpc.call(
            "res.currency",
            "search_read",
            [[["name", "=", DEV_CURRENCY]]],
            {"fields": ["active"], "context": {"active_test": False}},
        )
        if not rows:
            raise CatalogWriteError(f"Odoo has no {DEV_CURRENCY} currency")
        currency_id = int(rows[0]["id"])
        if not rows[0]["active"]:
            self._rpc.call("res.currency", "write", [[currency_id], {"active": True}])
            self.report.changes.append(f"currency {DEV_CURRENCY} activated")
        return currency_id

    def _company_currency(self, company_id: int, currency_id: int) -> None:
        (company,) = self._rpc.call(
            "res.company", "read", [[company_id]], {"fields": ["name", "currency_id"]}
        )
        if company["currency_id"] and company["currency_id"][0] == currency_id:
            return
        try:
            self._rpc.call("res.company", "write", [[company_id], {"currency_id": currency_id}])
        except xmlrpc.client.Fault as exc:  # journal items already exist (accounting)
            self.report.warnings.append(
                f"company {company['name']!r} keeps {company['currency_id'][1]}: Odoo refused "
                f"to change its currency to {DEV_CURRENCY} ({exc.faultString.strip()[:200]})"
            )
            return
        self.report.changes.append(f"company {company['name']!r}: currency {DEV_CURRENCY}")

    def _pricelists(self, company_ids: list[int], currency_id: int) -> None:
        rows = self._rpc.call(
            "product.pricelist",
            "search_read",
            [[["company_id", "in", [*company_ids, False]]]],
            {"fields": ["name", "currency_id"]},
        )
        for row in rows:
            if row["currency_id"] and row["currency_id"][0] == currency_id:
                continue
            self._rpc.call(
                "product.pricelist", "write", [[row["id"]], {"currency_id": currency_id}]
            )
            self.report.changes.append(f"pricelist {row['name']!r}: currency {DEV_CURRENCY}")


def localize_odoo(
    conn: OdooConnection,
    *,
    allow_remote: bool = False,
    proxy_factory: ProxyFactory | None = None,
) -> LocalizationReport:
    """Put the development Odoo in `conn` in pt_BR and BRL; safe to run again."""
    ensure_local_odoo(conn.url, allow_remote=allow_remote)
    try:
        rpc = OdooRpc(conn, proxy_factory)
    except OdooLoginError as exc:
        raise CatalogWriteError(str(exc)) from exc
    return OdooLocalizer(rpc, login=conn.user).localize()
