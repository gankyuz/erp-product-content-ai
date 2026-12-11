"""OdooPublisher (T09) against the fake Odoo 18 of conftest.py (XML-RPC marshalling included).

RN-07: dry run by default, audit of every real write, only the e-commerce fields
of ADR 0004 and never ``description_sale``. No real Odoo is touched.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentItem, ContentState
from erp_product_content_ai.domain.publishing import ECOMMERCE_FIELDS
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.odoo import (
    AttributeLine,
    OdooConnection,
    OdooPublisher,
    TemplateSpec,
    VariantSpec,
    write_catalog,
)
from erp_product_content_ai.infrastructure.odoo.publisher import (
    ForbiddenFieldError,
    _GuardedRpc,
    check_writable,
    field_values,
)
from tests.builders import a_content_item, a_draft, a_product

if TYPE_CHECKING:  # the fake lives in tests/integration/odoo/conftest.py (fixture `odoo`)
    from conftest import FakeOdoo

LOCAL = OdooConnection(url="http://localhost:8069", db="catalogo", user="admin", password="admin")
WHEN = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
COLORS, SIZES = ("Branco", "Preto"), ("P", "M")
FASHION_SKUS = [f"MOD-0001-{c[:3].upper()}-{s}" for c in COLORS for s in SIZES]


def _mug(sku: str) -> TemplateSpec:
    return TemplateSpec(
        name=f"Caneca {sku}",
        category="Casa e cozinha",
        list_price=49.9,
        description_sale="Texto que vai para o pedido e a nota.",
        attribute_lines=(AttributeLine(attribute="Material", values=("Inox",)),),
        variants=(VariantSpec(sku=sku, combination={}),),
    )


def _tshirt() -> TemplateSpec:
    return TemplateSpec(
        name="Camiseta básica Trama Urbana",
        category="Moda",
        list_price=59.9,
        attribute_lines=(
            AttributeLine(attribute="Marca", values=("Trama Urbana",)),
            AttributeLine(attribute="Cor", values=COLORS, creates_variants=True),
            AttributeLine(attribute="Tamanho", values=SIZES, creates_variants=True),
        ),
        variants=tuple(
            VariantSpec(sku=f"MOD-0001-{c[:3].upper()}-{s}", combination={"Cor": c, "Tamanho": s})
            for c in COLORS
            for s in SIZES
        ),
    )


@pytest.fixture
def catalog(odoo: FakeOdoo) -> FakeOdoo:
    write_catalog(LOCAL, [_mug("COZ-0001"), _mug("COZ-0002"), _tshirt()], proxy_factory=odoo.proxy)
    odoo.calls.clear()
    odoo.requests.clear()
    return odoo


@pytest.fixture
def audit(tmp_path: Path) -> Path:
    return tmp_path / "runs" / "audit.jsonl"


def _publisher(odoo: FakeOdoo, audit: Path, **kwargs: Any) -> OdooPublisher:
    return OdooPublisher(
        LOCAL, audit_log=audit, proxy_factory=odoo.proxy, now=lambda: WHEN, **kwargs
    )


def _product(sku: str, *, neutral: bool = False) -> Product:
    builder = a_product().with_sku(sku).named("Camiseta básica Trama Urbana").priced_at(999.0)
    return builder.without_attributes().build() if neutral else builder.build()


def _item(sku: str = "COZ-0001", *, neutral: bool = False, **text: str) -> ContentItem:
    item = a_content_item().for_product(_product(sku)).in_state(ContentState.APPROVED).build()
    if neutral:  # the publisher's own checks, not RN-11: the stored item keeps its approval
        item = item.model_copy(update={"product": _product(sku, neutral=True)})
    if not text:
        return item
    return item.model_copy(update={"draft": item.draft.model_copy(update=text)})


def _template_id(odoo: FakeOdoo, sku: str) -> int:
    variant = next(r for r in odoo.rows("product.product") if r["default_code"] == sku)
    return int(variant["product_tmpl_id"])


def _writes(odoo: FakeOdoo) -> list[tuple[str, list[Any], dict[str, Any]]]:
    return [(m, a, kw) for m, meth, a, kw in odoo.requests if meth == "write"]


def _audit_lines(audit: Path) -> list[dict[str, Any]]:
    if not audit.exists():
        return []
    return [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]


# --- RN-07: dry run by default ------------------------------------------------------------


def test_rn07_dry_run_is_the_default_and_writes_nothing(catalog: FakeOdoo, audit: Path) -> None:
    result = _publisher(catalog, audit).publish(_item())
    assert result.dry_run and result.success
    assert _writes(catalog) == []
    assert _audit_lines(audit) == []  # a dry run is not a publication
    assert catalog.template_of("COZ-0001").get("description_ecommerce") is None


def test_rn07_dry_run_shows_before_and_after(catalog: FakeOdoo, audit: Path) -> None:
    catalog.template_of("COZ-0001")["website_meta_title"] = "Título antigo"
    result = _publisher(catalog, audit).publish(_item(meta_title="Caneca de inox 350 ml"))
    assert set(result.before) == set(result.after) == set(ECOMMERCE_FIELDS)
    assert result.before["website_meta_title"] == "Título antigo"
    assert result.before["description_ecommerce"] is None  # False in Odoo
    assert result.after["website_meta_title"] == "Caneca de inox 350 ml"


def test_rn07_real_write_needs_dry_run_false(catalog: FakeOdoo, audit: Path) -> None:
    result = _publisher(catalog, audit).publish(_item(), dry_run=False)
    assert result.success and not result.dry_run
    [(model, args, _)] = _writes(catalog)
    assert model == "product.template"
    assert sorted(args[1]) == sorted(ECOMMERCE_FIELDS)
    assert result.after == {f: catalog.template_of("COZ-0001")[f] for f in ECOMMERCE_FIELDS}


# --- RN-07, ADR 0004: only the e-commerce fields ----------------------------------------


def test_rn07_never_writes_description_sale(catalog: FakeOdoo, audit: Path) -> None:
    before = catalog.template_of("COZ-0001")["description_sale"]
    _publisher(catalog, audit).publish(_item(), dry_run=False)
    assert all("description_sale" not in args[1] for _, args, _ in _writes(catalog))
    assert catalog.template_of("COZ-0001")["description_sale"] == before


def test_rn07_refuses_an_attempt_to_write_description_sale(catalog: FakeOdoo) -> None:
    with pytest.raises(ForbiddenFieldError, match="description_sale"):
        check_writable("product.template", {"description_sale": "texto"})
    guarded = _GuardedRpc(_FakeRpc(catalog))
    template_id = _template_id(catalog, "COZ-0001")
    with pytest.raises(ForbiddenFieldError, match="description_sale"):
        guarded.call("product.template", "write", [[template_id], {"description_sale": "x"}])
    assert _writes(catalog) == []  # refused before reaching Odoo


@pytest.mark.parametrize(
    ("model", "method", "values"),
    [
        ("product.template", "write", {"name": "Outro nome"}),
        ("product.template", "write", {"website_meta_keywords": "a, b"}),
        ("product.product", "write", {"description_ecommerce": "<p>x</p>"}),
        ("product.template", "create", {"description_ecommerce": "<p>x</p>"}),
        ("product.template", "unlink", {}),
    ],
)
def test_rn07_refuses_fields_models_and_methods_outside_adr_0004(
    catalog: FakeOdoo, model: str, method: str, values: dict[str, str]
) -> None:
    guarded = _GuardedRpc(_FakeRpc(catalog))
    with pytest.raises(ForbiddenFieldError):
        guarded.call(model, method, [[1], values])
    assert catalog.requests == []


class _FakeRpc:
    def __init__(self, odoo: FakeOdoo) -> None:
        self.odoo = odoo

    def call(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any:
        return self.odoo.execute(model, method, args, kwargs or {})


# --- mapping and HTML -------------------------------------------------------------------


def test_maps_the_draft_parts_to_the_adr_0004_fields() -> None:
    draft = (
        a_draft()
        .with_text("short_description", "Caneca de inox.")
        .with_text("long_description", "Primeiro parágrafo.\n\nSegundo parágrafo.")
        .with_text("meta_title", "Caneca de inox 350 ml")
        .with_text("meta_description", "Caneca de inox com 350 ml.")
        .build()
        .model_copy(update={"bullets": ["Capacidade: 350 ml", "Material: inox"]})
    )
    assert field_values(draft) == {
        "description_ecommerce": "<p>Caneca de inox.</p>"
        "<ul><li>Capacidade: 350 ml</li><li>Material: inox</li></ul>",
        "website_description": "<p>Primeiro parágrafo.</p><p>Segundo parágrafo.</p>",
        "website_meta_title": "Caneca de inox 350 ml",
        "website_meta_description": "Caneca de inox com 350 ml.",
    }


def test_text_from_the_model_is_escaped_never_markup() -> None:
    draft = (
        a_draft()
        .with_text("short_description", 'Caneca <script>alert("x")</script> & cia')
        .with_text("long_description", "Linha 1\nLinha <b>2</b>")
        .with_text("meta_title", "Caneca <i>inox</i>")
        .build()
        .model_copy(update={"bullets": ["<img src=x onerror=1>"]})
    )
    values = field_values(draft)
    assert "<script>" not in values["description_ecommerce"]
    assert "&lt;script&gt;" in values["description_ecommerce"]
    assert "&amp; cia" in values["description_ecommerce"]
    assert "<li>&lt;img src=x onerror=1&gt;</li>" in values["description_ecommerce"]
    assert values["website_description"] == "<p>Linha 1<br>Linha &lt;b&gt;2&lt;/b&gt;</p>"
    assert values["website_meta_title"] == "Caneca <i>inox</i>"  # plain text field, not HTML


def test_no_bullets_no_empty_list() -> None:
    draft = a_draft().build().model_copy(update={"bullets": []})
    assert "<ul>" not in field_values(draft)["description_ecommerce"]


# --- language ----------------------------------------------------------------------------


def test_reads_and_writes_in_the_website_language(catalog: FakeOdoo, audit: Path) -> None:
    catalog.tables["res.lang"][2] = {"code": "pt_BR", "name": "Portuguese (BR)"}
    catalog.tables["website"][1]["default_lang_id"] = 2
    _publisher(catalog, audit).publish(_item(), dry_run=False)
    template_calls = [kw for m, _, _, kw in catalog.requests if m == "product.template"]
    assert template_calls and all(kw["context"] == {"lang": "pt_BR"} for kw in template_calls)
    assert _audit_lines(audit)[0]["lang"] == "pt_BR"


def test_a_given_language_wins_over_the_website(catalog: FakeOdoo, audit: Path) -> None:
    _publisher(catalog, audit, lang="pt_BR").publish(_item())
    assert ("website", "search_read") not in catalog.calls


# --- audit --------------------------------------------------------------------------------


def test_rn07_every_real_write_goes_to_the_audit_log(catalog: FakeOdoo, audit: Path) -> None:
    catalog.template_of("COZ-0001")["website_meta_title"] = "Título antigo"
    publisher = _publisher(catalog, audit)
    publisher.publish(_item("COZ-0001", meta_title="Novo título"), dry_run=False)
    publisher.publish(_item("COZ-0002"), dry_run=False)
    first, second = _audit_lines(audit)
    assert first["at"] == WHEN.isoformat()
    assert (first["sku"], first["channel"], first["success"]) == ("COZ-0001", "site", True)
    assert first["before"]["website_meta_title"] == "Título antigo"
    assert first["after"]["website_meta_title"] == "Novo título"
    assert first["odoo"] == {
        "url": LOCAL.url,
        "db": "catalogo",
        "template_id": _template_id(catalog, "COZ-0001"),
    }
    assert "password" not in json.dumps(first)
    assert second["sku"] == "COZ-0002"


def test_rn07_a_failed_write_is_audited_too(catalog: FakeOdoo, audit: Path) -> None:
    catalog.crash_when = lambda model, method: method == "write"
    result = _publisher(catalog, audit).publish(_item(), dry_run=False)
    assert not result.success and "simulated crash" in (result.error or "")
    [line] = _audit_lines(audit)
    assert line["success"] is False and line["error"]


# --- refusals per item -------------------------------------------------------------------


def test_rn07_refuses_content_that_is_not_approved(catalog: FakeOdoo, audit: Path) -> None:
    pending = a_content_item().in_state(ContentState.PENDING_REVIEW).build()
    result = _publisher(catalog, audit).publish(pending, dry_run=False)
    assert not result.success and "RN-07" in (result.error or "")
    assert catalog.requests == []


@pytest.mark.parametrize("channel", [Channel.MARKETPLACE, Channel.EMAIL])
def test_channels_without_erp_fields_are_refused(
    catalog: FakeOdoo, audit: Path, channel: Channel
) -> None:
    item = (
        a_content_item()
        .for_product(_product("COZ-0001"))
        .on_channel(channel)
        .in_state(ContentState.APPROVED)
        .build()
    )
    result = _publisher(catalog, audit).publish(item, dry_run=False)
    assert not result.success and channel.value in (result.error or "")
    assert catalog.requests == []


def test_unknown_sku_fails_without_writing(catalog: FakeOdoo, audit: Path) -> None:
    result = _publisher(catalog, audit).publish(_item("NAO-EXISTE"), dry_run=False)
    assert not result.success and "NAO-EXISTE" in (result.error or "")
    assert _writes(catalog) == []


# --- fashion: variants share the template -------------------------------------------------


def test_fashion_template_is_published_through_its_representative_only(
    catalog: FakeOdoo, audit: Path
) -> None:
    representative = min(FASHION_SKUS)  # MOD-0001-BRA-M
    publisher = _publisher(catalog, audit)
    for sku in FASHION_SKUS:
        result = publisher.publish(_item(sku, neutral=True), dry_run=False)
        if sku == representative:
            assert result.success, result.error
        else:
            assert not result.success
            assert f"published through {representative}" in (result.error or "")
    assert len(_writes(catalog)) == 1
    assert catalog.template_of(representative)["description_ecommerce"]


def test_fashion_text_that_names_its_colour_or_size_is_refused(
    catalog: FakeOdoo, audit: Path
) -> None:
    sku = min(FASHION_SKUS)  # Branco, M
    for text in ("Camiseta branco de algodão.", "Camiseta tamanho M."):
        item = _item(sku, neutral=True, long_description=text)
        result = _publisher(catalog, audit).publish(item, dry_run=False)
        assert not result.success and "one variant only" in (result.error or "")
    assert _writes(catalog) == []


def test_fashion_size_letters_are_matched_as_whole_words_with_case(
    catalog: FakeOdoo, audit: Path
) -> None:
    sku = min(FASHION_SKUS)
    item = _item(sku, neutral=True, long_description="Malha macia, modelagem reta; 1,5 m de fio.")
    result = _publisher(catalog, audit).publish(item)
    assert result.success, result.error
