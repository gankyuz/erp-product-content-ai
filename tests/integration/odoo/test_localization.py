"""Localization of the development Odoo (T20): pt_BR and BRL, idempotent.

Runs against a small fake of the Odoo 18 models involved, with the rules the
localizer depends on: a language is activated only through the
``base.language.install`` wizard (``res.lang._activate_lang`` is private,
R04-A30), the wizard adds the language to the websites it is given, and a
company with journal items refuses a new currency. The real Odoo is checked by
running ``erp-content seed`` twice (see docs/process/orchestration-log.md).
"""

from __future__ import annotations

import xmlrpc.client
from typing import Any

import pytest

from erp_product_content_ai.infrastructure.odoo import (
    DEV_CURRENCY,
    DEV_LANGUAGE,
    OdooConnection,
    OdooLocalizer,
    RemoteOdooRefusedError,
    localize_odoo,
)

WRITES = {"create", "write", "lang_install"}


class FakeOdoo:
    """The records ``OdooLocalizer`` reads and writes, as a fresh development database has them."""

    def __init__(self, *, journal_items: bool = False, pricelist: bool = True) -> None:
        self.journal_items = journal_items
        self.calls: list[tuple[str, str]] = []
        self.tables: dict[str, dict[int, dict[str, Any]]] = {
            "res.lang": {
                1: {"code": "en_US", "name": "English (US)", "active": True},
                60: {"code": "pt_BR", "name": "Portuguese (BR)", "active": False},
            },
            "website": {
                1: {
                    "name": "My Website",
                    "default_lang_id": 1,
                    "language_ids": [1],
                    "company_id": 1,
                }
            },
            "res.users": {2: {"login": "admin", "lang": "en_US"}},
            "res.currency": {
                1: {"name": "USD", "active": True},
                5: {"name": "BRL", "active": False},
            },
            "res.company": {1: {"name": "My Company", "currency_id": 1}},
            "product.pricelist": (
                {1: {"name": "Default", "currency_id": 1, "company_id": 1}} if pricelist else {}
            ),
            "base.language.install": {},
        }

    def call(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any:
        self.calls.append((model, method))
        kwargs = kwargs or {}
        table = self.tables[model]
        if method == "search_read":
            active_test = (kwargs.get("context") or {}).get("active_test", True)
            ids = [i for i, row in table.items() if self._match(row, args[0], active_test)]
            return [self._read(model, i) for i in ids]
        if method == "read":
            return [self._read(model, i) for i in args[0]]
        if method == "create":
            new_id = max(table, default=0) + 1
            table[new_id] = dict(args[0])
            return new_id
        if method == "write":
            ids, values = args
            for i in ids:
                self._write(model, table[i], values)
            return True
        if method == "lang_install":
            for wizard_id in args[0]:
                wizard = table[wizard_id]
                ((_, _, lang_ids),) = wizard["lang_ids"]
                ((_, _, website_ids),) = wizard.get("website_ids", [(6, 0, [])])
                for lang_id in lang_ids:
                    self.tables["res.lang"][lang_id]["active"] = True
                    for site_id in website_ids:
                        langs = self.tables["website"][site_id]["language_ids"]
                        if lang_id not in langs:
                            langs.append(lang_id)
            return {"type": "ir.actions.client", "tag": "reload"}
        raise NotImplementedError(f"{model}.{method}")

    def _match(self, row: dict[str, Any], domain: list[Any], active_test: bool) -> bool:
        if active_test and row.get("active") is False:
            return False
        for field, op, value in domain:
            have = row.get(field, False)
            if op == "=" and have != value:
                return False
            if op == "in" and have not in value:
                return False
        return True

    def _read(self, model: str, record_id: int) -> dict[str, Any]:
        row = {"id": record_id, **self.tables[model][record_id]}
        related = {"default_lang_id": "res.lang", "company_id": "res.company"}
        related |= {"currency_id": "res.currency"}
        for field, target in related.items():
            if field in row and row[field]:
                row[field] = [row[field], self.tables[target][row[field]]["name"]]
        return row

    def _write(self, model: str, row: dict[str, Any], values: dict[str, Any]) -> None:
        if model == "res.company" and "currency_id" in values and self.journal_items:
            raise xmlrpc.client.Fault(
                2,
                "You cannot change the currency of the company since some journal items "
                "already exist",
            )
        for field, value in values.items():
            if field == "language_ids":
                ((command, _, lang_ids),) = value
                assert command == 6, "the localizer replaces the website languages"
                row["language_ids"] = list(lang_ids)
            else:
                row[field] = value

    def writes(self) -> list[tuple[str, str]]:
        return [c for c in self.calls if c[1] in WRITES]


def _localize(odoo: FakeOdoo) -> list[str]:
    return OdooLocalizer(odoo, login="admin").localize().changes


def test_first_run_puts_the_site_in_brazilian_portuguese_and_reais() -> None:
    odoo = FakeOdoo()
    changes = _localize(odoo)
    pt_br = 60
    assert odoo.tables["res.lang"][pt_br]["active"]
    site = odoo.tables["website"][1]
    assert site["default_lang_id"] == pt_br and site["language_ids"] == [pt_br]
    assert odoo.tables["res.users"][2]["lang"] == DEV_LANGUAGE
    assert odoo.tables["res.currency"][5]["active"]
    assert odoo.tables["res.company"][1]["currency_id"] == 5
    assert odoo.tables["product.pricelist"][1]["currency_id"] == 5
    assert ("base.language.install", "lang_install") in odoo.calls
    assert changes == [
        "language pt_BR installed",
        "website 'My Website': only language and default pt_BR",
        "user 'admin': language pt_BR",
        f"currency {DEV_CURRENCY} activated",
        "company 'My Company': currency BRL",
        "pricelist 'Default': currency BRL",
    ]


def test_second_run_changes_nothing() -> None:
    odoo = FakeOdoo()
    _localize(odoo)
    before = {m: {i: dict(r) for i, r in t.items()} for m, t in odoo.tables.items()}
    odoo.calls.clear()
    assert _localize(odoo) == []
    assert odoo.writes() == []
    assert {m: {i: dict(r) for i, r in t.items()} for m, t in odoo.tables.items()} == before


def test_a_database_already_in_pt_br_only_gets_what_is_missing() -> None:
    odoo = FakeOdoo(pricelist=False)
    odoo.tables["res.lang"][60]["active"] = True
    odoo.tables["website"][1]["language_ids"] = [1, 60]
    assert _localize(odoo) == [
        "website 'My Website': only language and default pt_BR",
        "user 'admin': language pt_BR",
        "currency BRL activated",
        "company 'My Company': currency BRL",
    ]
    assert ("base.language.install", "create") not in odoo.calls


def test_a_company_with_journal_items_keeps_its_currency_with_a_warning() -> None:
    odoo = FakeOdoo(journal_items=True)
    report = OdooLocalizer(odoo, login="admin").localize()
    assert odoo.tables["res.company"][1]["currency_id"] == 1
    assert len(report.warnings) == 1
    assert "keeps USD" in report.warnings[0] and "journal items" in report.warnings[0]
    assert odoo.tables["website"][1]["default_lang_id"] == 60  # the rest is done


@pytest.mark.parametrize("url", ["http://odoo.example.com:8069", "https://192.168.0.10"])
def test_refuses_odoo_outside_localhost(url: str) -> None:
    conn = OdooConnection(url=url, db="catalogo", user="admin", password="admin")

    def no_connection(endpoint: str) -> Any:
        raise AssertionError(f"tried to connect to {endpoint}")

    with pytest.raises(RemoteOdooRefusedError):
        localize_odoo(conn, proxy_factory=no_connection)
