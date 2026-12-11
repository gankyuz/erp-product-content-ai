"""Publication (T09) against the real development Odoo.

Since T18 the development Odoo holds the food catalog (café, mel e chocolate),
which has no variants: the main test publishes two simple products. The
fashion case (one text per template, published through its first variant)
runs only when the Odoo was seeded with ``--profile multicategoria``, and is
skipped otherwise, saying so.

Writes for real (``dry_run=False``) on two templates, reads them back through
``OdooProductSource`` and checks that ``description_sale`` did not change. The
original values of the four ADR 0004 fields are restored at the end, even when
the test fails, so the catalog the other tests read stays as the seed left it.
The restore goes through the publisher's own guard (only ADR 0004 fields).

Since T20 the seed puts the development Odoo in pt_BR, and the audit log must
record that the text was written in ``pt_BR``.

Run with `uv run pytest -m odoo` after `erp-content seed`.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.bootstrap import AppBuilder, MissingSettingError
from erp_product_content_ai.domain.content import ContentItem, ContentState
from erp_product_content_ai.infrastructure.odoo import (
    DEV_LANGUAGE,
    OdooConnection,
    OdooProductSource,
    OdooPublisher,
    OdooRpc,
)
from erp_product_content_ai.infrastructure.odoo.publisher import PUBLISHED_FIELDS, _GuardedRpc
from tests.builders import a_content_item, a_product

pytestmark = pytest.mark.odoo

SIMPLE_SKUS = ("ALI-0001", "ALI-0002")  # food catalog (T18): no variants
FASHION_PREFIX = "MOD-0001-"  # only with `erp-content seed --profile multicategoria`


@pytest.fixture(scope="module")
def conn() -> OdooConnection:
    builder = AppBuilder.from_env()
    try:
        conn = builder.settings.odoo_connection()
    except MissingSettingError as exc:
        pytest.skip(str(exc))
    builder.build_devtools().ensure_local_odoo(conn.url)  # never against a remote Odoo
    return conn


def _rpc(conn: OdooConnection) -> _GuardedRpc:
    return _GuardedRpc(OdooRpc(conn))


def _template(rpc: _GuardedRpc, sku: str) -> int:
    [variant] = rpc.call(
        "product.product",
        "search_read",
        [[["default_code", "=", sku]]],
        {"fields": ["product_tmpl_id"]},
    )
    return int(variant["product_tmpl_id"][0])


def _fashion_representative(rpc: _GuardedRpc) -> str | None:
    rows = rpc.call(
        "product.product",
        "search_read",
        [[["default_code", "=like", f"{FASHION_PREFIX}%"]]],
        {"fields": ["default_code"]},
    )
    if not rows:
        return None
    assert len(rows) > 1, "the seed's first fashion template should have several variants"
    return min(str(r["default_code"]) for r in rows)


def _snapshot(rpc: _GuardedRpc, template_id: int, lang: str) -> dict[str, Any]:
    [row] = rpc.call(
        "product.template",
        "read",
        [[template_id]],
        {"fields": [*PUBLISHED_FIELDS, "description_sale"], "context": {"lang": lang}},
    )
    return {k: v for k, v in row.items() if k != "id"}


def _approved(sku: str, *, neutral: bool) -> ContentItem:
    product = a_product().with_sku(sku).named("Produto de teste T09").priced_at(999.0)
    if neutral:  # a fashion template text: no colour, no size
        product = product.without_attributes()
    item = a_content_item().for_product(product.build()).in_state(ContentState.APPROVED).build()
    draft = item.draft.model_copy(
        update={
            "short_description": f"Texto de teste da T09 para {sku}.",
            "bullets": ["Primeiro tópico", "Segundo tópico"],
            "long_description": "Parágrafo um.\n\nParágrafo dois <com> & escapes.",
            "meta_title": f"Teste T09 {sku}",
            "meta_description": "Descrição meta de teste da T09.",
        }
    )
    return item.model_copy(update={"draft": draft})


Saved = dict[str, tuple[int, str, dict[str, Any]]]


@contextmanager
def _restored(conn: OdooConnection, skus: tuple[str, ...]) -> Iterator[Saved]:
    """SKU -> (template id, language, original values); restored at the end."""
    rpc = _rpc(conn)
    lang = OdooPublisher(conn)._language(rpc)
    saved = {}
    for sku in skus:
        template_id = _template(rpc, sku)
        saved[sku] = (template_id, lang, _snapshot(rpc, template_id, lang))
    try:
        yield saved
    finally:
        for template_id, lang, values in saved.values():
            restore = {f: values[f] for f in PUBLISHED_FIELDS}  # False stays False (R04-A28)
            rpc.call(
                "product.template", "write", [[template_id], restore], {"context": {"lang": lang}}
            )
            assert {f: _snapshot(rpc, template_id, lang)[f] for f in PUBLISHED_FIELDS} == restore


def _publish_and_check(
    conn: OdooConnection, originals: Saved, items: dict[str, ContentItem], tmp_path: Path
) -> OdooProductSource:
    audit = tmp_path / "audit.jsonl"
    publisher = OdooPublisher(conn, audit_log=audit)

    dry = {sku: publisher.publish(item) for sku, item in items.items()}
    assert all(r.success and r.dry_run for r in dry.values()), dry
    assert not audit.exists()

    results = {sku: publisher.publish(item, dry_run=False) for sku, item in items.items()}
    assert all(r.success and not r.dry_run for r in results.values()), results

    rpc = _rpc(conn)
    source = OdooProductSource.from_settings(AppBuilder.from_env().settings)
    read_back = {p.sku: p for p in source.fetch(ProductQuery.all()) if p.sku in items}
    for sku, (template_id, lang, before) in originals.items():
        now = _snapshot(rpc, template_id, lang)
        assert now["description_sale"] == before["description_sale"]  # ADR 0004
        assert results[sku].before == {
            f: (before[f] if isinstance(before[f], str) else None) for f in PUBLISHED_FIELDS
        }
        assert results[sku].after == {f: now[f] for f in PUBLISHED_FIELDS}
        assert now["website_meta_title"] == f"Teste T09 {sku}"
        assert read_back[sku].existing_description == (
            f"Texto de teste da T09 para {sku}.\nPrimeiro tópico\nSegundo tópico"
        )
        assert read_back[sku].existing_description != before["description_ecommerce"]
    lines = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    assert [line["sku"] for line in lines] == list(items)
    # T20: the site, and so the published text, is in Brazilian Portuguese (ADR 0004)
    assert {line["lang"] for line in lines} == {DEV_LANGUAGE}, "run `erp-content seed` first"
    return source


@pytest.fixture
def originals(conn: OdooConnection) -> Iterator[Saved]:
    with _restored(conn, SIMPLE_SKUS) as saved:
        yield saved


def test_rn07_publishes_two_food_products_for_real(
    conn: OdooConnection, originals: Saved, tmp_path: Path
) -> None:
    items = {sku: _approved(sku, neutral=False) for sku in originals}
    _publish_and_check(conn, originals, items, tmp_path)


@pytest.fixture
def fashion_skus(conn: OdooConnection) -> tuple[str, str]:
    fashion = _fashion_representative(_rpc(conn))
    if fashion is None:
        pytest.skip(
            "no fashion product in the development Odoo: the food catalog (T18) has no "
            "variants; seed with `erp-content seed --profile multicategoria` to run this"
        )
    return SIMPLE_SKUS[0], fashion


@pytest.fixture
def fashion_originals(conn: OdooConnection, fashion_skus: tuple[str, str]) -> Iterator[Saved]:
    with _restored(conn, fashion_skus) as saved:
        yield saved


def test_rn07_publishes_a_fashion_template_through_its_first_variant(
    conn: OdooConnection, fashion_originals: Saved, tmp_path: Path
) -> None:
    simple, fashion = fashion_originals
    items = {simple: _approved(simple, neutral=False), fashion: _approved(fashion, neutral=True)}
    source = _publish_and_check(conn, fashion_originals, items, tmp_path)
    publisher = OdooPublisher(conn)

    # the other variants of the fashion template are not written through
    sibling = next(
        p.sku
        for p in source.fetch(ProductQuery.all())
        if p.sku.startswith(FASHION_PREFIX) and p.sku != fashion
    )
    refused = publisher.publish(_approved(sibling, neutral=True), dry_run=False)
    assert not refused.success and f"published through {fashion}" in (refused.error or "")
