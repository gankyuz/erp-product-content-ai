"""Stage 6 — human review queue (FastAPI + Jinja2 + HTMX, ADR 0005).  Task: T08.

Run: ``erp-content review serve`` (``--port``, ``--db``, ``--reviewer``); fill a
demo queue first with ``erp-content review demo-queue``.

One page per item: routing reasons and validation findings on top (with the
severity), source attributes on the left, the generated text on the right
(every field). Actions: approve (A), edit (E, opens the text form), reject
(R, a RejectionReason from a list is required), previous/next (K/J). An item
with an ``error`` finding cannot be approved as it is (RN-11): the button is
disabled with the reason, the A key shows the reason instead of approving, and
the approve route refuses it too (409), whatever the page sent. After a
decision HTMX swaps in only the next item (``#item``) and pushes its URL; an
edit that breaks a policy comes back in the form, with what was typed and the
findings (422). Without JavaScript the same forms work with full pages.

Language (ADR 0010, T17): everything on the screen is Brazilian Portuguese.
The texts come from ``i18n.Messages`` (codes and parameters of the domain,
labels of the catalog); the English ``message`` of the domain is never shown.
HTTP errors (404, 405, 422, 500...) are pages, or ``#item`` fragments for
HTMX, in Portuguese, never FastAPI's JSON.

review_seconds: every rendered item carries ``opened_at`` (server clock, from
``ReviewContent.open``) in a hidden field; the decision sends it back and the
use case measures the time until the decision. Opening the edit form, or a
form that comes back with an error, keeps the original ``opened_at``.

Wiring (ADR 0009, section 6): ``create_app`` receives the ``ReviewContent``
use case built by the ``AppBuilder`` and the catalog rules (for the labels);
routes get the use case through ``Depends``. HTMX is served from ``static/``
(no CDN); its version is ``HTMX_VERSION``.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import Depends, FastAPI, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException

from erp_product_content_ai.application.use_cases import (
    ContentNotFoundError,
    ReviewContent,
    ReviewRun,
)
from erp_product_content_ai.domain.catalog import (
    CatalogRules,
    Completeness,
    Product,
    completeness,
)
from erp_product_content_ai.domain.content import (
    ApprovalBlockedError,
    ContentDraft,
    ContentItem,
    ContentState,
    InvalidEditError,
    RejectionReason,
    ValidationFinding,
)
from erp_product_content_ai.domain.shared import Channel, DomainError, Sku
from erp_product_content_ai.interfaces.web.i18n import Messages

HERE = Path(__file__).parent
HTMX_VERSION = "2.0.11"  # static/htmx.min.js, from the npm package htmx.org (0BSD license)
TEXT_FIELDS = ("title", "short_description", "long_description", "meta_title", "meta_description")
# Model names shown as words (the offline generator of the demo queue is not a model).
MODEL_NAMES = {"offline": "gerador de demonstração, sem IA"}
# Titles of the error pages; any other status gets the generic one.
ERROR_TITLES = {
    404: "Página não encontrada",
    405: "Ação não permitida",
    422: "Dados inválidos",
    500: "Erro interno",
}
ERROR_DETAILS = {
    404: "O endereço não corresponde a nenhuma página da fila de revisão.",
    405: "Esta ação não pode ser feita por este endereço.",
    422: "O endereço ou o formulário tem um valor que a fila não reconhece.",
    500: "Algo deu errado no servidor. A decisão pode não ter sido gravada; "
    "volte para a fila e confira o item.",
}

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EditForm:
    """What the reviewer typed in the edit form, kept as typed."""

    title: str
    short_description: str
    long_description: str
    bullets: str  # one per line
    meta_title: str
    meta_description: str
    keywords: str  # comma-separated

    @classmethod
    def of(cls, draft: ContentDraft) -> EditForm:
        return cls(
            title=draft.title,
            short_description=draft.short_description,
            long_description=draft.long_description,
            bullets="\n".join(draft.bullets),
            meta_title=draft.meta_title,
            meta_description=draft.meta_description,
            keywords=", ".join(draft.keywords),
        )

    def applied_to(self, draft: ContentDraft) -> ContentDraft:
        """The draft with the typed text; model, prompt and citations stay the generated ones."""
        values = {
            **draft.model_dump(),
            **{name: getattr(self, name).strip() for name in TEXT_FIELDS},
            "bullets": [b.strip() for b in self.bullets.splitlines() if b.strip()],
            "keywords": [k.strip() for k in self.keywords.split(",") if k.strip()],
        }
        return ContentDraft.model_validate(values)


def create_app(review: ReviewContent, *, reviewer: str, catalog: CatalogRules) -> FastAPI:
    """The review queue web app over the ``ReviewContent`` use case.

    ``catalog`` gives the labels of attributes and categories shown on the page.
    """
    if not reviewer.strip():
        raise ValueError("create_app() needs the reviewer's name")
    app = FastAPI(title="Fila de revisão", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.review = review
    app.state.reviewer = reviewer.strip()
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.globals.update(
        HTMX_VERSION=HTMX_VERSION,
        t=Messages(catalog),
        model_name=lambda model: MODEL_NAMES.get(model, model),
        item_url=item_url,
        completeness=lambda product: _completeness(product, catalog),
    )
    app.state.templates = templates
    _routes(app)
    _errors(app)
    return app


def _completeness(product: Product, catalog: CatalogRules) -> Completeness:
    """How complete the record is (ADR 0011, A.4), for the "Cadastro: 6 de 11" line."""
    return completeness(product, catalog)


def get_review(request: Request) -> ReviewContent:
    review: ReviewContent = request.app.state.review
    return review


Review = Annotated[ReviewContent, Depends(get_review)]
OpenedAt = Annotated[str, Form()]


def item_url(item: ContentItem, suffix: str = "") -> str:
    return f"/items/{item.channel.value}/{quote(item.sku, safe='')}{suffix}"


def _routes(app: FastAPI) -> None:
    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, review: Review) -> Response:
        queue = review.queue()
        if queue:
            return RedirectResponse(item_url(queue[0]), status_code=303)
        return _render(request, review, None)

    @app.get("/items/{channel}/{sku}", response_class=HTMLResponse)
    def show(
        request: Request, review: Review, channel: Channel, sku: str, opened_at: str = ""
    ) -> Response:
        opened = review.open(Sku(sku), channel)
        started = _parse_time(opened_at) or opened.opened_at
        return _render(request, review, opened.item, opened_at=started)

    @app.get("/items/{channel}/{sku}/edit", response_class=HTMLResponse)
    def edit_form(
        request: Request, review: Review, channel: Channel, sku: str, opened_at: str = ""
    ) -> Response:
        opened = review.open(Sku(sku), channel)
        started = _parse_time(opened_at) or opened.opened_at
        return _render(
            request,
            review,
            opened.item,
            opened_at=started,
            form=EditForm.of(opened.item.edited_draft or opened.item.draft),
        )

    @app.post("/items/{channel}/{sku}/approve", response_class=HTMLResponse)
    def approve(
        request: Request, review: Review, channel: Channel, sku: str, opened_at: OpenedAt = ""
    ) -> Response:
        run = _run(request, review, sku, channel, opened_at)
        return _decide(request, review, run.approve(), opened_at)

    @app.post("/items/{channel}/{sku}/edit", response_class=HTMLResponse)
    def edit(
        request: Request,
        review: Review,
        channel: Channel,
        sku: str,
        title: Annotated[str, Form()] = "",
        short_description: Annotated[str, Form()] = "",
        long_description: Annotated[str, Form()] = "",
        bullets: Annotated[str, Form()] = "",
        meta_title: Annotated[str, Form()] = "",
        meta_description: Annotated[str, Form()] = "",
        keywords: Annotated[str, Form()] = "",
        opened_at: OpenedAt = "",
    ) -> Response:
        form = EditForm(
            title=title,
            short_description=short_description,
            long_description=long_description,
            bullets=bullets,
            meta_title=meta_title,
            meta_description=meta_description,
            keywords=keywords,
        )
        item = review.open(Sku(sku), channel).item
        try:
            draft = form.applied_to(item.draft)
            return _decide(
                request,
                review,
                _run(request, review, sku, channel, opened_at).edit(draft),
                opened_at,
                form=form,
            )
        except InvalidEditError as exc:
            return _render(
                request,
                review,
                item,
                opened_at=_parse_time(opened_at),
                form=form,
                findings=exc.findings,
                error="A edição não foi salva: corrija os erros abaixo.",
                status_code=422,
            )

    @app.post("/items/{channel}/{sku}/reject", response_class=HTMLResponse)
    def reject(
        request: Request,
        review: Review,
        channel: Channel,
        sku: str,
        reason: Annotated[str, Form()] = "",
        opened_at: OpenedAt = "",
    ) -> Response:
        try:
            chosen = RejectionReason(reason)
        except ValueError:
            item = review.open(Sku(sku), channel).item
            return _render(
                request,
                review,
                item,
                opened_at=_parse_time(opened_at),
                rejecting=True,
                error="Escolha o motivo da rejeição (RN-08).",
                status_code=422,
            )
        run = _run(request, review, sku, channel, opened_at)
        return _decide(request, review, run.reject(chosen), opened_at)


def _errors(app: FastAPI) -> None:
    """Every error answer in Portuguese, as a page or an HTMX fragment (ADR 0010)."""

    @app.exception_handler(ContentNotFoundError)
    def not_found(request: Request, exc: ContentNotFoundError) -> Response:
        messages: Messages = request.app.state.templates.env.globals["t"]
        return _render(
            request,
            request.app.state.review,
            None,
            error=f"Item não encontrado: {exc.sku} ({messages.channel(exc.channel)}).",
            status_code=404,
        )

    @app.exception_handler(HTTPException)
    def http_error(request: Request, exc: HTTPException) -> Response:
        return _error_page(request, exc.status_code)

    @app.exception_handler(RequestValidationError)
    def invalid_request(request: Request, exc: RequestValidationError) -> Response:
        log.info("invalid request to %s: %s", request.url.path, exc.errors())
        return _error_page(request, 422)

    @app.exception_handler(Exception)
    def server_error(request: Request, exc: Exception) -> Response:
        log.exception("error answering %s", request.url.path, exc_info=exc)
        return _error_page(request, 500)


def _error_page(request: Request, status_code: int) -> HTMLResponse:
    """A page (or the ``#item`` fragment) that does not depend on the queue: it is
    also the answer when the queue itself cannot be read."""
    context = {
        "status": status_code,
        "title": ERROR_TITLES.get(status_code, "Não foi possível atender o pedido"),
        "detail": ERROR_DETAILS.get(status_code, "Volte para a fila e tente de novo."),
        "reviewer": request.app.state.reviewer,
        "body": "_error.html",
    }
    templates: Jinja2Templates = request.app.state.templates
    name = "_error.html" if _is_htmx(request) else "page.html"
    return templates.TemplateResponse(request, name, context, status_code=status_code)


def _run(
    request: Request, review: ReviewContent, sku: str, channel: Channel, opened_at: str
) -> ReviewRun:
    run = review.decide(Sku(sku), channel).by(request.app.state.reviewer)
    started = _parse_time(opened_at)
    return run if started is None else run.opened_at(started)


def _decide(
    request: Request,
    review: ReviewContent,
    run: ReviewRun,
    opened_at: str,
    *,
    form: EditForm | None = None,
) -> Response:
    """Execute the decision; answer with the next item of the queue.

    InvalidEditError is left to the caller (it renders the form again).
    """
    messages: Messages = request.app.state.templates.env.globals["t"]
    before = review.queue()
    try:
        decided = run.execute()
    except InvalidEditError:
        raise
    except ApprovalBlockedError as exc:  # RN-11: the route refuses it, not only the button
        log.info("approval refused for %s/%s: %s", run.sku, run.channel.value, exc)
        item = review.open(run.sku, run.channel).item
        return _render(
            request,
            review,
            item,
            opened_at=_parse_time(opened_at),
            error=messages.approval_blocked(),
            status_code=409,
        )
    except DomainError as exc:
        log.info("decision refused for %s/%s: %s", run.sku, run.channel.value, exc)
        item = review.open(run.sku, run.channel).item
        return _render(
            request,
            review,
            item,
            opened_at=_parse_time(opened_at),
            form=form,
            error=(
                f"Decisão recusada: este item está {messages.state(item.state)}; só itens "
                "na fila podem ser aprovados, editados ou rejeitados."
            ),
            status_code=409,
        )
    following = _after(before, decided)
    message = f"{messages.done(decided.state)}: {decided.sku}"
    if not _is_htmx(request):
        target = item_url(following) if following else "/"
        return RedirectResponse(target, status_code=303)
    if following is None:
        response = _render(request, review, None, message=message)
        response.headers["HX-Push-Url"] = "/"
        return response
    opened = review.open(Sku(following.sku), following.channel)
    response = _render(request, review, opened.item, opened_at=opened.opened_at, message=message)
    response.headers["HX-Push-Url"] = item_url(following)
    return response


def _after(before: Sequence[ContentItem], decided: ContentItem) -> ContentItem | None:
    """The item that followed ``decided`` in the queue and is still pending, else the first."""
    keys = [(i.sku, i.channel) for i in before]
    key = (decided.sku, decided.channel)
    position = keys.index(key) if key in keys else -1
    rest = [i for i in before[position + 1 :] if (i.sku, i.channel) != key]
    rest += [i for i in before[: max(position, 0)] if (i.sku, i.channel) != key]
    return rest[0] if rest else None


def _render(
    request: Request,
    review: ReviewContent,
    item: ContentItem | None,
    *,
    opened_at: datetime | None = None,
    form: EditForm | None = None,
    findings: Sequence[ValidationFinding] = (),
    rejecting: bool = False,
    message: str | None = None,
    error: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    queue = review.queue()
    keys = [(i.sku, i.channel) for i in queue]
    position = (
        keys.index((item.sku, item.channel)) if item and (item.sku, item.channel) in keys else None
    )
    previous = queue[position - 1] if position is not None and position > 0 else None
    following = queue[position + 1] if position is not None and position + 1 < len(queue) else None
    if item is not None and position is None and queue:
        following = queue[0]  # a decided item: J goes back to the queue
    context: dict[str, Any] = {
        "item": item,
        "queue_size": len(queue),
        "position": None if position is None else position + 1,
        "previous": previous,
        "following": following,
        "opened_at": opened_at.isoformat() if opened_at else "",
        "form": form,
        "edit_findings": list(findings),
        "rejecting": rejecting,
        "message": message,
        "error": error,
        "reviewer": request.app.state.reviewer,
        "pending": item is not None and item.state == ContentState.PENDING_REVIEW,
        "body": "_item.html",
    }
    templates: Jinja2Templates = request.app.state.templates
    name = "_item.html" if _is_htmx(request) else "page.html"
    return templates.TemplateResponse(request, name, context, status_code=status_code)


def _is_htmx(request: Request) -> bool:
    headers: Mapping[str, str] = request.headers
    return headers.get("HX-Request") == "true"


def _parse_time(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None
