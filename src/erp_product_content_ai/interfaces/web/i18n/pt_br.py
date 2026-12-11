"""Brazilian Portuguese texts of the review queue (ADR 0010): one wording per code.

The domain gives codes and parameters (``ValidationFinding.message_code`` and
``params``, ``DataIssue``, ``RoutingReason``, the enums); this module holds the
text a reviewer reads for each of them, in one place, so the language can be
reviewed (and, one day, another one offered) without touching the rules.

Each wording is a function of a ``Words`` object (labels of attributes,
categories, channels and fields; Brazilian number formats) and the parameters.
A missing parameter raises ``KeyError``, which ``Messages`` turns into the
generic text of the fallback.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Protocol

from erp_product_content_ai.domain.catalog import IssueSeverity, UnitErrorReason
from erp_product_content_ai.domain.content import (
    ContentState,
    FindingSeverity,
    RejectionReason,
    RoutingReasonCode,
)
from erp_product_content_ai.domain.shared import Channel, MessageParams, ParamValue


class Words(Protocol):
    """What a wording needs to name things (implemented by ``Messages``)."""

    def attribute(self, key: ParamValue) -> str: ...
    def category(self, key: ParamValue) -> str: ...
    def channel(self, value: ParamValue) -> str: ...
    def field(self, name: ParamValue) -> str: ...
    def number(self, value: ParamValue) -> str: ...
    def price(self, value: ParamValue) -> str: ...


Wording = Callable[[Words, MessageParams], str]

# --- enums --------------------------------------------------------------------------

CHANNELS: Mapping[Channel, str] = {
    Channel.SITE: "Site",
    Channel.MARKETPLACE: "Marketplace",
    Channel.EMAIL: "E-mail",
}
STATES: Mapping[ContentState, str] = {
    ContentState.GENERATED: "gerado",
    ContentState.VALIDATED: "validado",
    ContentState.AUTO_APPROVED: "aprovado automaticamente",
    ContentState.PENDING_REVIEW: "na fila",
    ContentState.APPROVED: "aprovado",
    ContentState.EDITED: "editado",
    ContentState.REJECTED: "rejeitado",
    ContentState.PUBLISHED: "publicado",
}
# After a decision, the line that confirms it ("Aprovado: CAN-001").
DONE: Mapping[ContentState, str] = {
    ContentState.APPROVED: "Aprovado",
    ContentState.EDITED: "Edição salva",
    ContentState.REJECTED: "Rejeitado",
}
FINDING_SEVERITIES: Mapping[FindingSeverity, str] = {
    FindingSeverity.ERROR: "Erro",
    FindingSeverity.WARNING: "Aviso",
}
ISSUE_SEVERITIES: Mapping[IssueSeverity, str] = {
    IssueSeverity.BLOCKING: "Bloqueante",
    IssueSeverity.WARNING: "Aviso",
}
REJECTION_REASONS: Mapping[RejectionReason, str] = {
    RejectionReason.INVENTED_FACT: "Inventou um fato",
    RejectionReason.WRONG_TONE: "Tom errado",
    RejectionReason.GENERIC_TEXT: "Texto genérico",
    RejectionReason.BAD_SOURCE_DATA: "Dado de origem ruim",
    RejectionReason.POLICY_VIOLATION: "Viola uma política",
    RejectionReason.OTHER: "Outro motivo",
}
# Fields of the text (ContentDraft) and of the product that findings and issues name.
FIELDS: Mapping[str, str] = {
    "title": "Título",
    "short_description": "Descrição curta",
    "long_description": "Descrição longa",
    "bullets": "Tópicos",
    "meta_title": "Título para buscadores",
    "meta_description": "Descrição para buscadores",
    "keywords": "Palavras-chave",
    "cited_attributes": "Atributos citados",
    "category": "Categoria",
}
UNIT_ERRORS: Mapping[UnitErrorReason, str] = {
    UnitErrorReason.NOT_A_NUMBER: "não é um número",
    UnitErrorReason.MIXED_SEPARATORS: "mistura ponto e vírgula de um jeito que não dá para ler",
    UnitErrorReason.AMBIGUOUS_SEPARATOR: ("o separador é ambíguo (pode ser de milhar ou decimal)"),
    UnitErrorReason.BAD_GROUPING: "os milhares estão agrupados de forma errada",
    UnitErrorReason.NOT_A_MEASURE: "não é uma medida com um número e uma unidade",
    UnitErrorReason.NO_UNIT: "falta a unidade",
    UnitErrorReason.WRONG_UNIT: "a unidade não serve para este atributo",
    UnitErrorReason.NOT_POSITIVE: "a medida precisa ser maior que zero",
}
# Codes of earlier issues that made a value unusable (``causes`` of missing_attribute).
ISSUE_CAUSES: Mapping[str, str] = {
    "unit_unknown": "unidade não reconhecida",
    "invalid_value": "valor inválido",
    "contradictory_attribute": "valores conflitantes",
}

# --- generic texts (fallback) ---------------------------------------------------------

UNKNOWN_FINDING = "Achado da regra {rule} sem descrição cadastrada"
UNKNOWN_ISSUE = "Problema de cadastro sem descrição cadastrada"
UNKNOWN_REASON = "Motivo de revisão sem descrição cadastrada"
UNKNOWN_LABEL = "sem descrição cadastrada"


# --- findings (content policies and the fidelity judge) ---------------------------


def _q(text: ParamValue) -> str:
    return f"“{text}”"


def _blocked_term(w: Words, p: MessageParams) -> str:
    text = f"Termo bloqueado: {_q(p['term'])} — {p['reason']}"
    if "proof_attribute" in p:
        attribute = _q(w.attribute(p["proof_attribute"]))
        value = p.get("proof_value")
        condition = f"o atributo {attribute}" + (f" = {_q(value)}" if value else "")
        if p.get("other_proofs"):
            condition += " ou outra prova cadastrada"
        text += f" (aceito se o produto tiver {condition})"
    return text


def _over_limit(w: Words, p: MessageParams) -> str:
    unit = "itens" if p["field"] == "bullets" else "caracteres"
    return (
        f"{w.field(p['field'])} com {w.number(p['size'])} {unit}; o máximo para o canal "
        f"{w.channel(p['channel'])} é {w.number(p['max'])}"
    )


def _meta_empty(w: Words, p: MessageParams) -> str:
    if p["field"] == "meta_description":
        return "A descrição para buscadores está vazia"
    return f"O campo {_q(w.field(p['field']))} está vazio"


FINDINGS: Mapping[str, Wording] = {
    "blocked_terms": _blocked_term,
    "cited_attributes.not_in_product": lambda w, p: (
        f"O texto diz usar o atributo {_q(w.attribute(p['attribute']))}, "
        "que o produto não tem no cadastro"
    ),
    "cited_attributes.not_used": lambda w, p: (
        f"O texto diz usar o atributo {_q(w.attribute(p['attribute']))}, "
        "mas o valor dele não aparece no texto"
    ),
    "duplicate_meta_description": lambda w, p: (
        f"Descrição para buscadores igual à de outro produto ({p['others']}); "
        "o recomendado é uma por produto"
    ),
    "fidelity_judge": lambda w, p: f"Afirmação sem base nos dados do produto: {p['reason']}",
    "lengths.over_limit": _over_limit,
    "lengths.bullets_total": lambda w, p: (
        f"Os tópicos somam {w.number(p['size'])} caracteres; o máximo para o canal "
        f"{w.channel(p['channel'])} é {w.number(p['max'])}"
    ),
    "lengths.meta_empty": _meta_empty,
    "lengths.meta_few_words": lambda w, p: (
        f"A descrição para buscadores tem {w.number(p['size'])} palavras; "
        f"o mínimo é {w.number(p['min'])}"
    ),
    "lengths.meta_hard_max": lambda w, p: (
        f"{w.field(p['field'])} com {w.number(p['size'])} caracteres passa do teto de "
        f"{w.number(p['max'])}, que pega texto quebrado"
    ),
    "materials_in_source": lambda w, p: (
        f"O texto cita o material {_q(p['material'])}, que não está no cadastro"
    ),
    "nbcal_notice": lambda w, p: (
        "Confira o aviso do Ministério da Saúde (Lei 11.265/2006, art. 5º): fórmulas e leites "
        "pedem a frase sobre o aleitamento materno; alimentos de transição, a frase "
        "“após os 6 meses”; mamadeiras, bicos e chupetas, nenhuma. O cadastro não tem o "
        "tipo de produto para decidir"
    ),
    "nbcal_promotion": lambda w, p: (
        f"Texto promocional ({_q(p['excerpt'])}) em produto cuja promoção a lei restringe "
        "(Lei 11.265/2006)"
    ),
    "nbcal_similarity": lambda w, p: (
        f"{_q(p['excerpt'])} pode sugerir semelhança com o leite materno ou o seio "
        "(Lei 11.265/2006, art. 10)"
    ),
    "numbers_in_source": lambda w, p: f"O texto cita {p['quantity']}, que não está no cadastro",
    "title_format.forbidden_chars": lambda w, p: (
        f"O título tem caracteres não permitidos no canal {w.channel(p['channel'])}: {p['chars']}"
    ),
    "title_format.repeated_word": lambda w, p: (
        f"O título repete a palavra {_q(p['word'])} {w.number(p['count'])} vezes; "
        f"o máximo é {w.number(p['max'])}"
    ),
    "title_format.all_caps": lambda w, p: "O título está todo em letras maiúsculas",
}
# Where the rule comes from (research ids), shown small next to the rule. The blocked
# terms carry their own source (config/blocked_terms.yaml).
FINDING_SOURCES: Mapping[str, str] = {
    "duplicate_meta_description": "R03-A4",
    "nbcal_notice": "R02-A28",
    "nbcal_promotion": "R02-S2",
    "nbcal_similarity": "R02-A37",
    "title_format.forbidden_chars": "R01-A11",
    "title_format.repeated_word": "R01-A11",
    "title_format.all_caps": "R01-A14",
}

# --- data issues (normalization, RN-01) ----------------------------------------------


def _causes(p: MessageParams) -> str:
    codes = [c for c in str(p.get("causes", "")).split(",") if c]
    if not codes:
        return ""
    named = ", ".join(ISSUE_CAUSES.get(c, UNKNOWN_LABEL) for c in codes)
    return f" (o valor foi descartado: {named})"


def _unit_unknown(w: Words, p: MessageParams) -> str:
    value = f" = {_q(p['value'])}" if "value" in p else ""
    reason = UNIT_ERRORS.get(UnitErrorReason(str(p["reason"])), UNKNOWN_LABEL)
    return f"{_q(p['label'])}{value}: {reason}; o valor foi ignorado"


def _unknown_category(w: Words, p: MessageParams) -> str:
    required = [k for k in str(p["required"]).split(",") if k]
    listed = ", ".join(w.attribute(k) for k in required)
    return (
        f"A categoria {_q(p['category'])} não está no catálogo; só foram conferidos os "
        f"atributos obrigatórios de qualquer produto ({listed})"
    )


def _out_of_order(w: Words, p: MessageParams) -> str:
    unit = f" {p['unit']}" if p.get("unit") else ""
    return (
        f"{w.attribute(p['smaller'])} ({w.number(p['smaller_value'])}{unit}) é maior que "
        f"{w.attribute(p['larger'])} ({w.number(p['larger_value'])}{unit}); "
        f"{_q(w.attribute(p['attribute']))} foi ignorado"
    )


ISSUES: Mapping[str, Wording] = {
    "missing_attribute.required": lambda w, p: (
        f"Falta o atributo obrigatório {_q(w.attribute(p['attribute']))}{_causes(p)}"
    ),
    "missing_attribute.recommended": lambda w, p: (
        f"Falta o atributo recomendado {_q(w.attribute(p['attribute']))}{_causes(p)}"
    ),
    "unknown_attribute": lambda w, p: (
        f"O atributo {_q(p['label'])} do ERP não está no catálogo; o valor foi ignorado"
    ),
    "unknown_category": _unknown_category,
    "unit_unknown": _unit_unknown,
    "invalid_value": lambda w, p: (
        f"{_q(p['label'])} veio como sim/não, mas deveria ser um texto; o valor foi ignorado"
    ),
    "contradictory_attribute.conflicting_values": lambda w, p: (
        f"{_q(w.attribute(p['attribute']))} veio com valores diferentes ({p['values']}); "
        "os valores foram ignorados"
    ),
    "contradictory_attribute.out_of_order": _out_of_order,
}

# --- completeness of the record (ADR 0011, A.4; T18) ---------------------------------


def COMPLETENESS(filled: int, expected: int) -> str:  # noqa: N802 - a wording, like the tables
    noun = "atributo esperado" if expected == 1 else "atributos esperados"
    return f"Cadastro: {filled} de {expected} {noun}"


def COMPLETENESS_MISSING(labels: str) -> str:  # noqa: N802
    return f"Faltam: {labels}"


COMPLETENESS_LOW = "cadastro pobre"

# --- approval blocked by errors (RN-11; T20) -------------------------------------------

APPROVAL_BLOCKED = "Este item tem erros: edite o texto ou rejeite."
APPROVAL_BLOCKED_DETAIL = "Só itens sem erro podem ser aprovados como estão (RN-11)."

# --- routing reasons (RN-05, RN-06) ---------------------------------------------------


def _count(n: ParamValue, one: str, many: str) -> str:
    return f"{n} {one}" if n == 1 else f"{n} {many}"


REASONS: Mapping[RoutingReasonCode, Wording] = {
    RoutingReasonCode.VALIDATION_ERRORS: lambda w, p: _count(
        p["count"], "erro de validação", "erros de validação"
    ),
    RoutingReasonCode.VALIDATION_WARNINGS: lambda w, p: _count(
        p["count"], "aviso de validação", "avisos de validação"
    ),
    RoutingReasonCode.SENSITIVE_CATEGORY: lambda w, p: (
        f"Categoria sensível: {w.category(p['category'])}"
    ),
    RoutingReasonCode.PRICE_THRESHOLD: lambda w, p: (
        f"Preço de {w.price(p['price'])}: a partir de {w.price(p['threshold'])} vai para revisão"
    ),
}
