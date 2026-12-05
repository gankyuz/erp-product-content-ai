"""Catalog writer (T02): Odoo 18 shape (R04), idempotency and the localhost guard.

Runs against the fake Odoo in conftest.py; no real Odoo is touched.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

from erp_product_content_ai.infrastructure.odoo import (
    AttributeLine,
    CatalogWriteError,
    CatalogWriteReport,
    OdooConnection,
    RemoteOdooRefusedError,
    TemplateSpec,
    VariantSpec,
    ensure_local_odoo,
    write_catalog,
)

if TYPE_CHECKING:  # the fake lives in tests/integration/odoo/conftest.py (fixture `odoo`)
    from conftest import FakeOdoo

LOCAL = OdooConnection(url="http://localhost:8069", db="catalogo", user="admin", password="admin")


def _mug(
    sku: str = "COZ-0001", material: str = "Inox", description: str | None = None
) -> TemplateSpec:
    return TemplateSpec(
        name=f"Caneca de {material.lower()} 350 ml Casa Aurora {sku}",
        category="Casa e cozinha",
        list_price=49.9,
        description_sale=description,
        attribute_lines=(
            AttributeLine(attribute="Marca", values=("Casa Aurora",)),
            AttributeLine(attribute="Material", values=(material,)),
            AttributeLine(attribute="Capacidade", values=("350 ml",)),
            AttributeLine(attribute="Cor", values=("Preto",), creates_variants=True),
        ),
        variants=(VariantSpec(sku=sku, combination={"Cor": "Preto"}),),
    )


def _tshirt(sku: str = "MOD-0001") -> TemplateSpec:
    colors, sizes = ("Branco", "Preto"), ("P", "M", "G")
    return TemplateSpec(
        name="Camiseta básica masculina 100% algodão Trama Urbana",
        category="Moda",
        list_price=59.9,
        description_sale="Camiseta básica de malha.",
        attribute_lines=(
            AttributeLine(attribute="Marca", values=("Trama Urbana",)),
            AttributeLine(attribute="Gênero", values=("Masculino",)),
            AttributeLine(attribute="Cor", values=colors, creates_variants=True),
            AttributeLine(attribute="Tamanho", values=sizes, creates_variants=True),
        ),
        variants=tuple(
            VariantSpec(sku=f"{sku}-{c[:3].upper()}-{s}", combination={"Cor": c, "Tamanho": s})
            for c in colors
            for s in sizes
        ),
    )


def _write(odoo: FakeOdoo, templates: list[TemplateSpec], **kwargs: Any) -> CatalogWriteReport:
    return write_catalog(LOCAL, templates, proxy_factory=odoo.proxy, **kwargs)


# --- localhost guard --------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    ["http://odoo.example.com:8069", "https://192.168.0.10", "http://localhost.evil.com", "odoo"],
)
def test_refuses_odoo_outside_localhost(odoo: FakeOdoo, url: str) -> None:
    conn = OdooConnection(url=url, db="catalogo", user="admin", password="admin")
    with pytest.raises(RemoteOdooRefusedError):
        write_catalog(conn, [_mug()], proxy_factory=odoo.proxy)
    assert odoo.urls == []  # refused before connecting


@pytest.mark.parametrize(
    "url", ["http://localhost:8069", "http://127.0.0.1:8069/", "HTTP://LOCALHOST"]
)
def test_accepts_localhost_and_loopback(url: str) -> None:
    ensure_local_odoo(url)


def test_remote_odoo_only_with_explicit_flag(odoo: FakeOdoo) -> None:
    remote = OdooConnection(
        url="http://odoo-dev.internal:8069", db="catalogo", user="admin", password="admin"
    )
    report = write_catalog(remote, [_mug()], proxy_factory=odoo.proxy, allow_remote=True)
    assert report.created == 1


def test_wrong_credentials_stop_before_writing(odoo: FakeOdoo) -> None:
    conn = LOCAL.__class__(url=LOCAL.url, db="catalogo", user="admin", password="wrong")
    with pytest.raises(CatalogWriteError, match="refused the login"):
        write_catalog(conn, [_mug()], proxy_factory=odoo.proxy)
    assert odoo.calls == []


# --- Odoo 18 shape (R04) ------------------------------------------------------------


def test_creates_consumable_template_in_root_category(odoo: FakeOdoo) -> None:
    _write(odoo, [_mug(description="Caneca de inox para café.")])
    (tmpl,) = odoo.rows("product.template")
    assert tmpl["type"] == "consu"  # R04-A2: no detailed_type in 18
    assert tmpl["description_sale"] == "Caneca de inox para café."
    (categ,) = odoo.rows("product.category")
    assert categ == {"name": "Casa e cozinha", "parent_id": False}
    assert odoo.line_values(tmpl) == {
        "Marca": ["Casa Aurora"],
        "Material": ["Inox"],
        "Capacidade": ["350 ml"],
        "Cor": ["Preto"],
    }


def test_empty_description_is_not_sent(odoo: FakeOdoo) -> None:
    _write(odoo, [_mug(description=None)])
    (tmpl,) = odoo.rows("product.template")
    assert tmpl["description_sale"] is False


def test_only_variant_attributes_create_variants(odoo: FakeOdoo) -> None:
    _write(odoo, [_mug(), _tshirt()])
    modes = {a["name"]: a["create_variant"] for a in odoo.rows("product.attribute")}
    assert modes == {
        "Marca": "no_variant",
        "Material": "no_variant",
        "Capacidade": "no_variant",
        "Gênero": "no_variant",
        "Cor": "always",
        "Tamanho": "always",
    }


def test_every_variant_gets_its_own_sku(odoo: FakeOdoo) -> None:
    spec = _tshirt()
    _write(odoo, [spec])
    assert sorted(odoo.variant_skus()) == sorted(spec.skus)
    for variant in spec.variants:  # the SKU sits on the variant with that color and size
        row = next(r for r in odoo.rows("product.product") if r["default_code"] == variant.sku)
        ptavs = odoo.tables["product.template.attribute.value"]
        values = odoo.tables["product.attribute.value"]
        names = {
            values[ptavs[p]["product_attribute_value_id"]]["name"]
            for p in row["product_template_attribute_value_ids"]
        }
        assert names == set(variant.combination.values())


def test_attribute_values_are_searched_before_created(odoo: FakeOdoo) -> None:
    # R04-A10: Odoo 18 accepts duplicate values, so the writer must reuse them.
    _write(odoo, [_mug("COZ-0001"), _mug("COZ-0002"), _mug("COZ-0003", material="Vidro")])
    inox = [v for v in odoo.rows("product.attribute.value") if v["name"] == "Inox"]
    assert len(inox) == 1
    assert len(odoo.rows("product.category")) == 1


def test_reuses_categories_and_values_created_by_someone_else(odoo: FakeOdoo) -> None:
    odoo.tables["product.category"][900] = {"name": "Casa e cozinha", "parent_id": False}
    odoo.tables["product.attribute"][901] = {"name": "Material", "create_variant": "no_variant"}
    odoo.tables["product.attribute.value"][902] = {"name": "Inox", "attribute_id": 901}
    report = _write(odoo, [_mug()])
    assert (report.categories_created, odoo.template_of("COZ-0001")["categ_id"]) == (0, 900)
    assert sum(v["name"] == "Inox" for v in odoo.rows("product.attribute.value")) == 1


def test_refuses_attribute_whose_variant_mode_differs(odoo: FakeOdoo) -> None:
    # R04-A9: create_variant cannot change once the attribute is in use.
    odoo.tables["product.attribute"][900] = {"name": "Cor", "create_variant": "no_variant"}
    with pytest.raises(CatalogWriteError, match="create_variant"):
        _write(odoo, [_mug()])


def test_turns_on_the_variants_setting(odoo: FakeOdoo) -> None:
    _write(odoo, [_mug()])
    assert odoo.variants_enabled


# --- idempotency -----------------------------------------------------------------------


def test_second_run_does_not_duplicate_anything(odoo: FakeOdoo) -> None:
    catalog = [_mug("COZ-0001"), _mug("COZ-0002", material="Vidro"), _tshirt()]
    first = _write(odoo, catalog)
    sizes, calls_before = odoo.sizes(), len(odoo.calls)
    second = _write(odoo, catalog)
    assert (first.created, second.created, second.skipped) == (3, 0, 3)
    assert odoo.sizes() == sizes
    writes = [c for c in odoo.calls[calls_before:] if c[1] in {"create", "write"}]
    assert writes == [("res.config.settings", "create")]


def test_resumes_a_run_interrupted_before_variant_skus(odoo: FakeOdoo) -> None:
    odoo.crash_when = lambda model, method: (model, method) == ("product.product", "write")
    with pytest.raises(Exception, match="SimulatedCrash"):
        _write(odoo, [_tshirt()])
    assert len(odoo.rows("product.template")) == 1 and odoo.variant_skus() == []

    odoo.crash_when = None
    report = _write(odoo, [_tshirt()])
    assert (report.created, report.resumed) == (0, 1)
    assert len(odoo.rows("product.template")) == 1
    assert sorted(odoo.variant_skus()) == sorted(_tshirt().skus)


def test_resumes_when_some_variant_skus_were_written(odoo: FakeOdoo) -> None:
    writes = iter(range(100))
    odoo.crash_when = lambda model, method: (
        (model, method) == ("product.product", "write") and next(writes) == 2
    )
    with pytest.raises(Exception, match="SimulatedCrash"):
        _write(odoo, [_tshirt()])
    assert 0 < len(odoo.variant_skus()) < 6

    odoo.crash_when = None
    report = _write(odoo, [_tshirt()])
    assert report.resumed == 1
    assert sorted(odoo.variant_skus()) == sorted(_tshirt().skus)
    assert len(odoo.rows("product.template")) == 1


# --- real XML-RPC wire ------------------------------------------------------------------


def test_writes_over_a_real_xmlrpc_server(odoo: FakeOdoo, xmlrpc_server: str) -> None:
    conn = OdooConnection(url=xmlrpc_server, db="catalogo", user="admin", password="admin")
    first = write_catalog(conn, [_mug(), _tshirt()])
    second = write_catalog(conn, [_mug(), _tshirt()])
    assert (first.created, second.skipped) == (2, 2)
    assert sorted(odoo.variant_skus()) == sorted(_mug().skus + _tshirt().skus)


# --- the seeded catalog --------------------------------------------------------------------


def test_seeded_catalog_is_written_once_with_every_sku(odoo: FakeOdoo) -> None:
    pytest.importorskip("faker")
    from erp_product_content_ai.infrastructure.config import load_catalog_rules
    from erp_product_content_ai.infrastructure.devtools.seed import generate_catalog

    catalog = generate_catalog(load_catalog_rules())
    first = _write(odoo, catalog.templates)
    sizes = odoo.sizes()
    second = _write(odoo, catalog.templates)

    assert first.created == len(catalog.products) == len(odoo.rows("product.template"))
    expected = sorted(sku for p in catalog.products for sku in p.template.skus)
    assert sorted(odoo.variant_skus()) == expected
    assert (second.created, second.skipped) == (0, len(catalog.products))
    assert odoo.sizes() == sizes
    labels = {lbl for a in load_catalog_rules().attributes.values() for lbl in a.labels}
    assert {a["name"] for a in odoo.rows("product.attribute")} <= labels
    pairs = [(v["attribute_id"], v["name"]) for v in odoo.rows("product.attribute.value")]
    assert len(pairs) == len(set(pairs))
