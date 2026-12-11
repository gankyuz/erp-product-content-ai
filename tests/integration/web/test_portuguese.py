"""Everything the review queue shows is Brazilian Portuguese (ADR 0010, T17).

Two kinds of test:

- the message catalog (``interfaces/web/i18n``) words every code the domain can
  emit, with the labels of the catalog and Brazilian numbers, prices and dates;
  a code without a wording falls back to a generic Portuguese text and is logged;
- every page of a queue with every kind of finding, routing reason, data issue,
  state and rejection reason, plus the refused edit and the error pages, is
  rendered; its visible text, without the text written by the generator and the
  values of the ERP, has no English word that has already appeared on the screen
  and no technical key.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from datetime import UTC, datetime
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.domain.catalog import (
    ISSUE_MESSAGE_CODES,
    Attribute,
    Completeness,
    DataIssue,
    IssueCode,
    IssueSeverity,
    Product,
    UnitErrorReason,
)
from erp_product_content_ai.domain.content import (
    FINDING_MESSAGE_CODES,
    ContentItem,
    ContentState,
    FindingSeverity,
    RejectionReason,
    RoutingReason,
    RoutingReasonCode,
    ValidationFinding,
    ValidationReport,
)
from erp_product_content_ai.domain.content.policies import check_lengths, route
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.interfaces.web.app import create_app
from erp_product_content_ai.interfaces.web.i18n import Messages, pt_br
from tests.builders import a_draft, a_product, policies_for, review_policy
from tests.builders.messages import every_finding, every_issue
from tests.fakes import FixedClock, InMemoryContentRepository

RULES = AppBuilder.for_tests().rules
CATALOG = RULES.catalog
T = Messages(CATALOG)
HX = {"HX-Request": "true"}
START = datetime(2026, 12, 10, 18, 30, tzinfo=UTC)

# --- the catalog covers every code ------------------------------------------------------


def test_every_finding_code_has_a_wording() -> None:
    assert set(pt_br.FINDINGS) == FINDING_MESSAGE_CODES


def test_every_issue_code_has_a_wording() -> None:
    assert set(pt_br.ISSUES) == ISSUE_MESSAGE_CODES


def test_every_routing_reason_state_channel_severity_and_rejection_reason_has_a_text() -> None:
    assert set(pt_br.REASONS) == set(RoutingReasonCode)
    assert set(pt_br.STATES) == set(ContentState)
    assert set(pt_br.CHANNELS) == set(Channel)
    assert set(pt_br.FINDING_SEVERITIES) == set(FindingSeverity)
    assert set(pt_br.ISSUE_SEVERITIES) == set(IssueSeverity)
    assert set(pt_br.REJECTION_REASONS) == set(RejectionReason)
    assert set(pt_br.UNIT_ERRORS) == set(UnitErrorReason)
    # the issues that drop a value, named in "missing_attribute" (see completeness.py)
    dropping = {IssueCode.UNIT_UNKNOWN, IssueCode.INVALID_VALUE, IssueCode.CONTRADICTORY_ATTRIBUTE}
    assert set(pt_br.ISSUE_CAUSES) == {c.value for c in dropping}


def test_every_field_a_finding_or_issue_names_has_a_label() -> None:
    fields = {f.field for f in every_finding() if f.field} | {"keywords"}
    assert fields <= set(pt_br.FIELDS)
    for issue in every_issue():  # attribute keys, ERP names or "category"
        assert (
            issue.field in pt_br.FIELDS
            or issue.field in CATALOG.attributes
            or (issue.code == "unknown_attribute")
        ), issue


def test_every_message_the_domain_emits_is_worded_without_fallback(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        texts = [T.finding(f) for f in every_finding()] + [T.issue(i) for i in every_issue()]
        texts += [T.reason(r) for r in _every_reason()]
    assert caplog.records == []
    fallbacks = {pt_br.UNKNOWN_ISSUE, pt_br.UNKNOWN_REASON}
    assert not [t for t in texts if t in fallbacks or "sem descrição cadastrada" in t]


# --- the wordings ---------------------------------------------------------------------


def _first(code: str) -> ValidationFinding:
    return next(f for f in every_finding() if f.message_code == code)


def _issue(code: str) -> DataIssue:
    return next(i for i in every_issue() if i.message_code == code)


def test_the_completeness_of_the_record_is_worded_in_portuguese() -> None:
    # ADR 0011, A.4 (T18): the catalog has the line, the missing list and the highlight.
    record = Completeness(
        expected=("brand", "product_type", "shelf_life", "roast_level"),
        filled=("brand", "product_type"),
    )
    assert T.completeness(record) == "Cadastro: 2 de 4 atributos esperados"
    assert T.completeness_missing(record) == "Faltam: Validade, Ponto de torra"
    assert T.completeness_low() == "cadastro pobre"
    full = Completeness(expected=("brand",), filled=("brand",))
    assert T.completeness(full) == "Cadastro: 1 de 1 atributo esperado"
    assert T.completeness_missing(full) == ""
    assert english_in(T.completeness(record) + " " + T.completeness_missing(record)) == []


def test_a_proof_by_value_is_worded_with_the_value() -> None:
    finding = ValidationFinding(
        rule="RN-04",
        check="blocked_terms",
        severity=FindingSeverity.ERROR,
        message="blocked term",
        evidence="sem glúten",
        params={
            "term": "sem glúten",
            "reason": "declaração obrigatória",
            "source": "R09-A28",
            "proof_attribute": "lifetime_warranty",
            "proof_value": "Não contém glúten",
            "other_proofs": 1,
        },
    )
    assert T.finding(finding).endswith(
        "(aceito se o produto tiver o atributo “Lifetime warranty” = “Não contém glúten” "
        "ou outra prova cadastrada)"
    )


def test_findings_read_naturally() -> None:
    numbers = [T.finding(f) for f in every_finding() if f.check == "numbers_in_source"]
    assert "O texto cita 500 ml, que não está no cadastro" in numbers
    blocked = [T.finding(f) for f in every_finding() if f.check == "blocked_terms"]
    assert (
        "Termo bloqueado: “100% seguro” — alegação absoluta; ônus da prova do anunciante "
        "(CDC art. 38; CONAR art. 27)"
    ) in blocked
    assert T.finding(_first("fidelity_judge")) == (
        "Afirmação sem base nos dados do produto: nenhum atributo fala em isolamento térmico"
    )
    assert T.finding(_first("cited_attributes.not_in_product")) == (
        "O texto diz usar o atributo “Faixa etária”, que o produto não tem no cadastro"
    )
    assert T.finding(_first("title_format.all_caps")) == "O título está todo em letras maiúsculas"
    long_title = next(
        f for f in every_finding() if f.message_code == "lengths.over_limit" and f.field == "title"
    )
    assert re.fullmatch(
        r"Título com \d+ caracteres; o máximo para o canal Site é 80", T.finding(long_title)
    )
    bullets = next(
        f
        for f in every_finding()
        if f.message_code == "lengths.over_limit" and f.field == "bullets"
    )
    assert T.finding(bullets) == "Tópicos com 6 itens; o máximo para o canal Marketplace é 5"


def test_rule_source_is_shown_discreetly() -> None:
    blocked = next(f for f in every_finding() if f.evidence == "100% seguro")
    assert T.finding_source(blocked) == "R02-A1, A3, A32 (P3)"
    assert T.finding_source(_first("title_format.all_caps")) == "R01-A14"
    assert T.finding_source(_first("numbers_in_source")) is None


def test_cited_attribute_evidence_is_not_the_technical_key() -> None:
    finding = _first("cited_attributes.not_in_product")
    assert finding.evidence == "age_range"
    assert T.evidence(finding) is None  # the message names "Faixa etária"
    assert T.evidence(_first("numbers_in_source")) is None  # quoted in the message
    assert T.evidence(_first("fidelity_judge")) == "conserva o café quente"
    assert T.field(None) == "Todo o texto" and T.field("meta_title") == "Título para buscadores"


def test_data_issues_name_attributes_by_their_labels() -> None:
    assert T.issue(_issue("missing_attribute.required")) == "Falta o atributo obrigatório “Marca”"
    assert T.issue(_issue("unit_unknown")) == (
        "“Largura” = “2 pol”: a unidade não serve para este atributo; o valor foi ignorado"
    )
    assert T.issue(_issue("contradictory_attribute.out_of_order")).startswith(
        "Peso líquido (500 g) é maior que Peso (300 g)"
    )
    assert T.issue(_issue("unknown_category")) == (
        "A categoria “Ferramentas” não está no catálogo; só foram conferidos os atributos "
        "obrigatórios de qualquer produto (Marca)"
    )
    assert T.issue_severity(IssueSeverity.BLOCKING) == "Bloqueante"


def test_routing_reasons_with_category_label_and_brazilian_prices() -> None:
    texts = [T.reason(r) for r in _every_reason()]
    assert texts == [
        "2 erros de validação",
        "1 aviso de validação",
        "Categoria sensível: Brinquedos",
        "Preço de R$ 1.299,90: a partir de R$ 500,00 vai para revisão",
    ]


def test_brazilian_numbers_prices_and_dates() -> None:
    assert (T.number(0.35), T.number(1800), T.number(5.5), T.number(350.0)) == (
        "0,35",
        "1800",
        "5,5",
        "350",
    )
    assert T.price(48.9) == "R$ 48,90" and T.price(12345.678) == "R$ 12.345,68"
    assert T.value(Attribute(key="width", value=5.5, unit="cm")) == "5,5 cm"
    assert T.value(Attribute(key="x", value=True)) == "Sim"
    assert T.date_time(datetime(2026, 1, 2, 3, 4, tzinfo=UTC)) == "02/01/2026 00:04"
    assert T.category("brinquedos") == "Brinquedos" and T.attribute("age_range") == "Faixa etária"


def test_unknown_code_falls_back_to_portuguese_and_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    strange = ValidationFinding(
        rule="RN-02", check="new_check", severity=FindingSeverity.ERROR, message="new thing"
    )
    with caplog.at_level(logging.WARNING):
        assert T.finding(strange) == "Achado da regra RN-02 sem descrição cadastrada"
        missing = DataIssue(
            code="unit_unknown", message="x", severity=IssueSeverity.WARNING, params={}
        )
        assert T.issue(missing) == "Problema de cadastro sem descrição cadastrada"
    logged = " ".join(r.getMessage() for r in caplog.records)
    assert "new_check" in logged and "unit_unknown" in logged


# --- no English on the screen ---------------------------------------------------------

# English words that have appeared on the screen, or could: the old messages of the
# domain, FastAPI's error answers, enum values and names of the code.
ENGLISH = frozenset(
    {
        "validation",
        "error",
        "errors",
        "warning",
        "warnings",
        "sensitive",
        "category",
        "blocked",
        "term",
        "claim",
        "without",
        "basis",
        "number",
        "measure",
        "present",
        "source",
        "attributes",
        "attribute",
        "price",
        "title",
        "capitals",
        "forbidden",
        "characters",
        "repeats",
        "word",
        "max",
        "hard",
        "empty",
        "fewer",
        "words",
        "cited",
        "used",
        "product",
        "data",
        "missing",
        "required",
        "recommended",
        "unknown",
        "value",
        "ignored",
        "conflicting",
        "greater",
        "than",
        "check",
        "ministry",
        "notice",
        "promotional",
        "similarity",
        "breast",
        "same",
        "unique",
        "should",
        "approved",
        "rejected",
        "pending",
        "review",
        "generated",
        "validated",
        "edited",
        "published",
        "reason",
        "invented",
        "wrong",
        "tone",
        "generic",
        "policy",
        "violation",
        "other",
        "channel",
        "not",
        "found",
        "detail",
        "internal",
        "server",
        "method",
        "allowed",
        "field",
        "input",
        "the",
        "is",
        "of",
        "and",
        "for",
        "none",
        "true",
        "false",
        "null",
        "meta",
        "description",
        "offline",
        "model",
    }
)
TECHNICAL = {
    *FINDING_MESSAGE_CODES,
    *(c.split(".")[0] for c in FINDING_MESSAGE_CODES),
    *ISSUE_MESSAGE_CODES,
    *(c.split(".")[0] for c in ISSUE_MESSAGE_CODES),
    *(c.value for c in RoutingReasonCode),
    *(s.value for s in ContentState if "_" in s.value),
    *(r.value for r in RejectionReason),
    *(u.value for u in UnitErrorReason),
    *(k for k in CATALOG.attributes if k != "material"),  # also a Portuguese word
    *(k for k in CATALOG.categories if "_" in k),
    "short_description",
    "long_description",
    "meta_title",
    "meta_description",
}


class _VisibleText(HTMLParser):
    """The text a person sees, without the generator's text and the ERP values
    (``data-origin``), commands (``code``), key names (``kbd``) and form values."""

    SKIP = frozenset({"script", "style", "code", "kbd", "textarea", "title"})
    VOID = frozenset({"input", "br", "meta", "link", "img", "hr"})

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[bool] = []  # skipped?
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.VOID:
            return
        hidden = tag in self.SKIP or any(name == "data-origin" for name, _ in attrs)
        self.stack.append(hidden or (bool(self.stack) and self.stack[-1]))

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.VOID and self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if not (self.stack and self.stack[-1]):
            self.parts.append(data)


def visible_text(html: str) -> str:
    parser = _VisibleText()
    parser.feed(html)
    return " ".join(" ".join(parser.parts).split())


def english_in(text: str) -> list[str]:
    words = re.findall(r"[\w\-]+", text.lower())
    found = [w for w in words if w in ENGLISH or w in TECHNICAL]
    found += [p for p in ("price >=", "error(s)", "warning(s)") if p in text.lower()]
    return found


def test_the_extractor_sees_english_when_there_is_some() -> None:
    html = '<p>2 validation error(s)</p><dd data-origin="erp">Blue</dd><p>brand: x</p>'
    text = visible_text(html)
    assert "Blue" not in text
    assert english_in(text) == ["validation", "error", "brand", "error(s)"]


def _every_reason() -> list[RoutingReason]:
    toy = a_product().in_category("brinquedos").priced_at(1299.9).build()
    errors = [
        ValidationFinding(rule="RN-02", check="numbers_in_source", severity="error", message="")
    ] * 2
    warnings = [
        ValidationFinding(rule="RN-02", check="cited_attributes", severity="warning", message="")
    ]
    report = ValidationReport(sku=toy.sku, channel=Channel.SITE, findings=[*errors, *warnings])

    return list(route(toy, report, review_policy()).reasons)


def _toy_with_issues(sku: str) -> Product:
    """A sensitive, expensive product with every non-blocking data issue."""
    issues = [i for i in every_issue() if i.severity == IssueSeverity.WARNING]
    product = (
        a_product()
        .with_sku(sku)
        .in_category("brinquedos")
        .priced_at(1299.9)
        .without_attributes()
        .with_attribute("brand", "Pião Mágico")
        .with_attribute("age_range", "A partir de 3 anos")
        .with_attribute("inmetro_registration", "396999/2026")
        .with_attribute("height", 30, "cm")
        .build()
    )
    return product.model_copy(update={"issues": issues})


def _item_with_every_finding(sku: str, channel: Channel) -> ContentItem:
    product = _toy_with_issues(sku)
    draft = a_draft().for_product(product).on_channel(channel).build()
    report = ValidationReport(sku=sku, channel=channel, findings=every_finding())
    return ContentItem.generated(product, draft).validated(report).routed(review_policy())


def _clean_item(sku: str) -> ContentItem:
    product = _toy_with_issues(sku)
    draft = a_draft().for_product(product).on_channel(Channel.SITE).build()
    report = policies_for(Channel.SITE).check(product, draft)
    return ContentItem.generated(product, draft).validated(report).routed(review_policy())


@pytest.fixture(scope="module")
def client() -> TestClient:
    repo = InMemoryContentRepository()
    for channel in Channel:
        repo.save(_item_with_every_finding(f"ALL-{channel.value}", channel))
    for reason in RejectionReason:
        repo.save(_clean_item(f"REJ-{reason.value}").rejected(reason))
    repo.save(_clean_item("APR-1").approved())
    repo.save(_clean_item("EDT-1").edited(_clean_item("EDT-1").draft, policies_for(Channel.SITE)))
    repo.save(_clean_item("PEND-1"))
    review = (
        AppBuilder.for_tests()
        .with_repository(repo)
        .with_clock(FixedClock(START))
        .build_review_queue()
        .review_content()
    )
    app = create_app(review, reviewer="ana", catalog=CATALOG)
    return TestClient(app, raise_server_exceptions=False)


def _pages(client: TestClient) -> Iterator[tuple[str, str]]:
    skus = [f"ALL-{c.value}" for c in Channel]
    skus += [f"REJ-{r.value}" for r in RejectionReason] + ["APR-1", "EDT-1", "PEND-1"]
    for sku in skus:
        channel = sku.split("-")[1] if sku.startswith("ALL-") else "site"
        url = f"/items/{channel}/{sku}"
        yield url, client.get(url).text
        yield f"{url} (HTMX)", client.get(url, headers=HX).text
    yield "edit form", client.get("/items/site/PEND-1/edit").text
    yield "home", client.get("/", follow_redirects=True).text


def test_every_item_page_shows_no_english_and_no_technical_key(client: TestClient) -> None:
    seen: dict[str, list[str]] = {}
    for name, html in _pages(client):
        assert '<html lang="pt-BR">' in html or "(HTMX)" in name
        found = english_in(visible_text(html))
        if found:
            seen[name] = found
    assert seen == {}


def test_the_page_of_every_finding_really_shows_them(client: TestClient) -> None:
    text = visible_text(client.get("/items/site/ALL-site").text)
    for finding in every_finding():
        assert T.finding(finding) in text
    for issue in every_issue():
        if issue.severity == IssueSeverity.WARNING:
            assert T.issue(issue) in text
    for reason in ("erros de validação", "Categoria sensível: Brinquedos", "R$ 1.299,90"):
        assert reason in text
    assert "Faixa etária" in text and "Registro Inmetro" in text  # labels, not keys


def test_refused_edit_and_rejection_without_reason_show_no_english(client: TestClient) -> None:
    item = _clean_item("PEND-1")
    d = item.draft
    data = {
        "title": "CANECA CANECA CANECA!",
        "short_description": d.short_description,
        "long_description": f"{d.long_description} Produto 100% seguro. Tampa de vidro.",
        "bullets": "\n".join(["Caneca " * 40] * 8),
        "meta_title": "",
        "meta_description": "Curta demais",
        "keywords": "",
    }
    for channel in ("site",):
        refused = client.post(f"/items/{channel}/PEND-1/edit", data=data, headers=HX)
        assert refused.status_code == 422
        text = visible_text(refused.text)
        assert "A edição não foi salva" in text and "Termo bloqueado" in text
        assert english_in(text) == []
    no_reason = client.post("/items/site/PEND-1/reject", data={"reason": ""}, headers=HX)
    assert no_reason.status_code == 422 and english_in(visible_text(no_reason.text)) == []


@pytest.mark.parametrize(
    ("method", "url", "status"),
    [
        ("get", "/nada", 404),
        ("get", "/items/site/NADA", 404),
        ("get", "/items/loja/X", 422),
        ("get", "/items/site/PEND-1/approve", 405),
    ],
)
@pytest.mark.parametrize("htmx", [False, True])
def test_error_pages_show_no_english(
    client: TestClient, method: str, url: str, status: int, htmx: bool
) -> None:
    response = client.request(method, url, headers=HX if htmx else {})
    assert response.status_code == status
    assert response.headers["content-type"].startswith("text/html")
    assert english_in(visible_text(response.text)) == []


def test_length_finding_of_the_channel_rules_is_worded() -> None:
    """The real limits of config/channels.yaml go into the text as numbers."""
    mug = a_product().build()
    draft = a_draft().for_product(mug).on_channel(Channel.EMAIL).build()
    draft = draft.model_copy(update={"bullets": ["a", "b", "c", "d"]})
    (finding,) = check_lengths(RULES.channels)(mug, draft)
    assert T.finding(finding) == "Tópicos com 4 itens; o máximo para o canal E-mail é 3"
