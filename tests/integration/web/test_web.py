"""Review queue web app (T08, ADR 0005) with FastAPI's TestClient."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.domain.content import ContentItem, ContentState, RejectionReason
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.interfaces.web.app import HERE, HTMX_VERSION, create_app
from tests.builders import a_content_item, a_product
from tests.fakes import FixedClock, InMemoryContentRepository

S = ContentState
START = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
HX = {"HX-Request": "true"}
CATALOG = AppBuilder.for_tests().rules.catalog
INVENTED = "Suporta até 90 graus."  # RN-02 error


def _pending(sku: str, extra: str = "") -> ContentItem:
    product = a_product().with_sku(sku).priced_at(999.0).build()
    return (
        a_content_item()
        .for_product(product)
        .with_extra_text(extra)
        .in_state(S.PENDING_REVIEW)
        .build()
    )


class Queue:
    def __init__(self, *items: ContentItem) -> None:
        self.repo = InMemoryContentRepository()
        for item in items:
            self.repo.save(item)
        self.clock = FixedClock(START)
        review = (
            AppBuilder.for_tests()
            .with_repository(self.repo)
            .with_clock(self.clock)
            .build_review_queue()
            .review_content()
        )
        self.client = TestClient(create_app(review, reviewer="ana", catalog=CATALOG))

    def stored(self, sku: str) -> ContentItem:
        item = self.repo.get(sku, Channel.SITE)
        assert item is not None
        return item


@pytest.fixture
def queue() -> Queue:
    return Queue(_pending("A-1", INVENTED), _pending("B-2"), _pending("C-3"))


def _opened_at(html: str) -> str:
    match = re.search(r'name="opened_at" value="([^"]+)"', html)
    assert match, "the item carries opened_at"
    return match.group(1)


# --- page -----------------------------------------------------------------------


def test_home_goes_to_the_first_item_of_the_queue(queue: Queue) -> None:
    response = queue.client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/items/site/A-1"


def test_item_page_shows_source_text_reasons_and_findings(queue: Queue) -> None:
    item = queue.stored("A-1")
    html = queue.client.get("/items/site/A-1").text
    assert '<main id="item"' in html and "htmx.min.js" in html
    # routing reasons and findings on top, with the severity, in Portuguese (ADR 0010)
    assert "<li>1 erro de validação</li>" in html
    assert "<li>Preço de R$ 999,00: a partir de R$ 500,00 vai para revisão</li>" in html
    assert 'class="sev sev-error">Erro</span>' in html and "RN-02" in html
    assert "O texto cita 90, que não está no cadastro" in html
    # source attributes on the left, by their labels (unknown keys written as words)
    assert "<dt>Categoria</dt><dd>Casa e cozinha</dd>" in html
    assert "<dt>Preço</dt><dd>R$ 999,00</dd>" in html
    for label, value in (("Material", "cerâmica"), ("Capacidade", "350 ml"), ("Cor", "azul")):
        assert f'<dt>{label}</dt><dd data-origin="erp">{value}</dd>' in html
    assert len(item.product.attributes) == 3
    # every field of the generated text on the right
    draft = item.draft
    for text in (draft.title, draft.short_description, draft.meta_title, draft.meta_description):
        assert text in html
    assert all(f"<li>{bullet}</li>" in html for bullet in draft.bullets)
    for label in (
        "Título",
        "Descrição curta",
        "Descrição longa",
        "Tópicos",
        "Título para buscadores",
        "Descrição para buscadores",
    ):
        assert f"<dt>{label}</dt>" in html
    assert "Meta title" not in html and "Meta description" not in html
    assert '<html lang="pt-BR">' in html
    assert "Gerado por: fake · versão do prompt: <code>v0</code>" in html
    # actions with their keys, and navigation
    assert 'data-key="a"' in html and 'data-key="e"' in html and 'data-key="r"' in html
    assert 'data-key="j"' in html and "1 de 3 na fila" in html


def _coffee(sku: str, **attributes: str) -> ContentItem:
    product = (
        a_product()
        .with_sku(sku)
        .named("Café torra média em grãos 250 g Grão Mineiro")
        .in_category("alimentos")
        .without_attributes()
        .with_attribute("brand", "Grão Mineiro")
        .priced_at(999.0)
    )
    for key, value in attributes.items():
        product = product.with_attribute(key, value)
    return a_content_item().for_product(product.build()).in_state(S.PENDING_REVIEW).build()


def test_rich_record_shows_its_completeness_without_highlight() -> None:
    # ADR 0011, A.4: brand, 4 of the category (product type, net weight, shelf life,
    # gluten) and 5 of the coffee type.
    rich = {
        "product_type": "Café",
        "shelf_life": "12 meses",
        "gluten_statement": "Não contém glúten",
        "coffee_group": "Torrado em grão",
        "coffee_species": "100% arábica",
        "roast_level": "Média",
        "sensory_notes": "Caramelo, chocolate",
        "origin_region": "Sul de Minas (MG)",
    }
    html = Queue(_coffee("CAF-1", **rich)).client.get("/items/site/CAF-1").text
    assert '<p class="completeness">Cadastro: 9 de 10 atributos esperados' in html
    assert "Faltam: Peso líquido" in html
    assert "cadastro pobre" not in html


def test_thin_record_is_highlighted_with_what_it_lacks() -> None:
    html = Queue(_coffee("CAF-2", product_type="Café")).client.get("/items/site/CAF-2").text
    assert '<p class="completeness low">Cadastro: 2 de 10 atributos esperados' in html
    assert "cadastro pobre" in html
    assert "Faltam: Peso líquido, Validade, Glúten, Grupo do café" in html


def test_warning_findings_show_as_warnings() -> None:
    queue = Queue(_pending("W-1", "O melhor do mercado."))
    html = queue.client.get("/items/site/W-1").text
    assert 'class="sev sev-warning">Aviso</span>' in html
    assert "<li>1 aviso de validação</li>" in html
    assert "Termo bloqueado: “o melhor do mercado” — superlativo" in html
    assert "fonte: R02-A3, A32, A33 (P12)" in html


def test_htmx_navigation_returns_only_the_item(queue: Queue) -> None:
    html = queue.client.get("/items/site/B-2", headers=HX).text
    assert "<html" not in html and '<main id="item"' in html
    assert "2 de 3 na fila" in html and 'data-key="k"' in html


def test_unknown_item_is_404(queue: Queue) -> None:
    response = queue.client.get("/items/site/NADA")
    assert response.status_code == 404
    assert "Item não encontrado: NADA (Site)." in response.text


@pytest.mark.parametrize("htmx", [False, True])
def test_unknown_page_is_a_404_page_in_portuguese(queue: Queue, htmx: bool) -> None:
    response = queue.client.get("/nada/por/aqui", headers=HX if htmx else {})
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")
    assert "Página não encontrada" in response.text and "Voltar para a fila" in response.text
    assert ("<html" in response.text) is not htmx  # HTMX gets only #item
    assert '<main id="item"' in response.text
    assert "Not Found" not in response.text and "detail" not in response.text


def test_unknown_channel_is_a_422_page_in_portuguese(queue: Queue) -> None:
    response = queue.client.get("/items/loja/A-1")
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("text/html")
    assert "Dados inválidos" in response.text
    assert "Input should be" not in response.text and "enum" not in response.text


def test_wrong_method_is_a_405_page_in_portuguese(queue: Queue) -> None:
    response = queue.client.get("/items/site/A-1/approve")
    assert response.status_code == 405
    assert "Ação não permitida" in response.text and "Method Not Allowed" not in response.text


@pytest.mark.parametrize("htmx", [False, True])
def test_server_error_is_a_500_page_in_portuguese(htmx: bool) -> None:
    class BrokenRepository(InMemoryContentRepository):
        def pending(self) -> list[ContentItem]:
            raise RuntimeError("database is locked")

    review = (
        AppBuilder.for_tests()
        .with_repository(BrokenRepository())
        .with_clock(FixedClock(START))
        .build_review_queue()
        .review_content()
    )
    app = create_app(review, reviewer="ana", catalog=CATALOG)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/", headers=HX if htmx else {})
    assert response.status_code == 500
    assert "Erro interno" in response.text and "Voltar para a fila" in response.text
    assert (
        "database is locked" not in response.text and "Internal Server Error" not in response.text
    )


def test_empty_queue_says_how_to_fill_it() -> None:
    html = Queue().client.get("/").text
    assert "Fila vazia" in html and "erp-content review demo-queue" in html


def test_htmx_is_served_from_the_repository() -> None:
    response = Queue().client.get("/static/htmx.min.js")
    assert response.status_code == 200
    assert f'version:"{HTMX_VERSION}"' in response.text
    assert (HERE / "static" / "htmx.LICENSE").exists()


# --- approve ---------------------------------------------------------------------


def test_approve_swaps_in_the_next_item_and_records_review_seconds(queue: Queue) -> None:
    opened = _opened_at(queue.client.get("/items/site/B-2").text)
    queue.clock.fixed = START + timedelta(seconds=37)
    response = queue.client.post("/items/site/B-2/approve", data={"opened_at": opened}, headers=HX)
    assert response.status_code == 200
    assert "<html" not in response.text  # only the item is swapped
    assert response.headers["HX-Push-Url"] == "/items/site/C-3"
    assert 'data-sku="C-3"' in response.text and "Aprovado: B-2" in response.text
    stored = queue.stored("B-2")
    assert stored.state == S.APPROVED
    assert stored.review is not None
    assert (stored.review.reviewer, stored.review.review_seconds) == ("ana", 37.0)
    assert stored.review.decided_at == START + timedelta(seconds=37)


def test_approve_without_htmx_redirects_to_the_next_item(queue: Queue) -> None:
    response = queue.client.post("/items/site/B-2/approve", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/items/site/C-3"
    assert queue.stored("B-2").state == S.APPROVED


BLOCKED = "Este item tem erros: edite o texto ou rejeite."


def _approve_button(html: str) -> str:
    match = re.search(r'<button class="btn approve"[^>]*>', html)
    assert match, "the pending item has the approve button"
    return match.group(0)


def test_rn11_item_with_errors_has_the_approve_button_disabled_with_the_reason(
    queue: Queue,
) -> None:
    html = queue.client.get("/items/site/A-1").text
    button = _approve_button(html)
    assert " disabled" in button and f'data-blocked="{BLOCKED}"' in button
    assert BLOCKED in html
    assert 'data-key="e"' in html and 'data-key="r"' in html  # edit and reject stay


def test_rn11_item_with_only_warnings_can_be_approved_from_the_page(queue: Queue) -> None:
    html = queue.client.get("/items/site/B-2").text
    assert " disabled" not in _approve_button(html) and BLOCKED not in html


@pytest.mark.parametrize("htmx", [False, True])
def test_rn11_the_approve_route_refuses_an_item_with_errors(queue: Queue, htmx: bool) -> None:
    response = queue.client.post(
        "/items/site/A-1/approve", headers=HX if htmx else {}, follow_redirects=False
    )
    assert response.status_code == 409
    assert BLOCKED in response.text and "RN-11:" not in response.text
    assert queue.stored("A-1").state == S.PENDING_REVIEW


def test_rn11_the_a_key_explains_instead_of_approving() -> None:
    script = (HERE / "static" / "review.js").read_text(encoding="utf-8")
    assert "el.dataset.blocked" in script and "showAlert(el.dataset.blocked)" in script


def test_last_decision_shows_the_empty_queue() -> None:
    queue = Queue(_pending("A-1"))
    response = queue.client.post("/items/site/A-1/approve", headers=HX)
    assert "Fila vazia" in response.text and response.headers["HX-Push-Url"] == "/"


def test_decision_on_an_item_already_decided_is_refused(queue: Queue) -> None:
    queue.client.post("/items/site/B-2/approve", headers=HX)
    response = queue.client.post("/items/site/B-2/approve", headers=HX)
    assert response.status_code == 409
    assert "Decisão recusada: este item está aprovado" in response.text
    assert "cannot be" not in response.text


# --- edit ------------------------------------------------------------------------


def _edit_data(item: ContentItem, **change: str) -> dict[str, str]:
    d = item.draft
    data = {
        "title": d.title,
        "short_description": d.short_description,
        "long_description": d.long_description,
        "bullets": "\n".join(d.bullets),
        "meta_title": d.meta_title,
        "meta_description": d.meta_description,
        "keywords": ", ".join(d.keywords),
    }
    return {**data, **change}


def test_edit_opens_the_form_with_every_field_and_keeps_the_timer(queue: Queue) -> None:
    opened = _opened_at(queue.client.get("/items/site/B-2").text)
    queue.clock.fixed = START + timedelta(seconds=5)
    html = queue.client.get("/items/site/B-2/edit", params={"opened_at": opened}, headers=HX).text
    assert 'id="edit-form"' in html
    for name in ("title", "short_description", "long_description", "bullets", "meta_title"):
        assert f'name="{name}"' in html
    assert _opened_at(html) == opened


def test_edit_saves_the_reviewer_text(queue: Queue) -> None:
    item = queue.stored("B-2")
    data = _edit_data(item, title="Caneca Aurora revisada", opened_at=START.isoformat())
    queue.clock.fixed = START + timedelta(seconds=90)
    response = queue.client.post("/items/site/B-2/edit", data=data, headers=HX)
    assert response.status_code == 200 and "Edição salva: B-2" in response.text
    stored = queue.stored("B-2")
    assert stored.state == S.EDITED
    assert stored.edited_draft is not None
    assert stored.edited_draft.title == "Caneca Aurora revisada"
    assert stored.edited_draft.bullets == item.draft.bullets
    assert stored.draft == item.draft  # RN-08: the generated text stays
    assert stored.review is not None and stored.review.review_seconds == 90.0


def test_edit_with_a_policy_error_comes_back_in_the_form_with_the_typed_text(
    queue: Queue,
) -> None:
    item = queue.stored("B-2")
    typed = f"{item.draft.long_description} {INVENTED} Texto que a revisora digitou."
    opened = START.isoformat()
    data = _edit_data(item, long_description=typed, title="Título digitado", opened_at=opened)
    response = queue.client.post("/items/site/B-2/edit", data=data, headers=HX)
    assert response.status_code == 422
    html = response.text
    assert "A edição não foi salva" in html and "RN-02" in html
    assert "O texto cita 90, que não está no cadastro" in html
    assert "number or measure" not in html
    assert 'id="edit-form"' in html
    assert "Texto que a revisora digitou." in html and 'value="Título digitado"' in html
    assert _opened_at(html) == opened
    assert queue.stored("B-2") == item  # nothing saved


# --- reject ----------------------------------------------------------------------


def test_reject_with_a_reason_from_the_list(queue: Queue) -> None:
    html = queue.client.get("/items/site/C-3").text
    for reason in RejectionReason:
        assert f'<option value="{reason.value}">' in html
    assert '<option value="generic_text">Texto genérico</option>' in html
    response = queue.client.post(
        "/items/site/C-3/reject", data={"reason": "generic_text"}, headers=HX
    )
    assert response.status_code == 200 and "Rejeitado: C-3" in response.text
    done = queue.client.get("/items/site/C-3").text
    assert "Este item está <strong>rejeitado</strong>" in done
    assert "em 06/12/2026 12:00" in done  # 15:00 UTC on Brasília time, dd/mm/aaaa hh:mm
    assert "motivo: Texto genérico" in done
    stored = queue.stored("C-3")
    assert (stored.state, stored.rejection_reason) == (S.REJECTED, RejectionReason.GENERIC_TEXT)


@pytest.mark.parametrize("data", [{}, {"reason": ""}, {"reason": "nao_gostei"}])
def test_rn08_reject_without_a_valid_reason_is_refused(queue: Queue, data: dict[str, str]) -> None:
    response = queue.client.post("/items/site/C-3/reject", data=data, headers=HX)
    assert response.status_code == 422
    assert "Escolha o motivo da rejeição" in response.text
    assert '<details class="reject" data-key="r" open>' in response.text
    assert queue.stored("C-3").state == S.PENDING_REVIEW


# --- the real database -----------------------------------------------------------


def test_decisions_are_saved_in_the_sqlite_queue(tmp_path: Path) -> None:
    builder = AppBuilder.for_tests().with_review_database(tmp_path / "q.db")
    queue = builder.with_clock(FixedClock(START)).build_review_queue()
    queue.repository.save(_pending("A-1"))
    client = TestClient(create_app(queue.review_content(), reviewer="ana", catalog=CATALOG))
    client.post("/items/site/A-1/reject", data={"reason": "wrong_tone"}, headers=HX)
    reread = builder.with_clock(FixedClock(START)).build_review_queue().repository
    stored = reread.get("A-1", Channel.SITE)
    assert stored is not None and stored.rejection_reason == RejectionReason.WRONG_TONE


def test_create_app_needs_a_reviewer() -> None:
    review = (
        AppBuilder.for_tests()
        .with_repository(InMemoryContentRepository())
        .with_clock(FixedClock())
        .build_review_queue()
        .review_content()
    )
    with pytest.raises(ValueError, match="reviewer"):
        create_app(review, reviewer=" ", catalog=CATALOG)
