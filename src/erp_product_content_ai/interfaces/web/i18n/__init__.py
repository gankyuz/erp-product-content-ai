"""What the review queue shows, in Brazilian Portuguese (ADR 0010).

``Messages`` words every code the domain emits (findings, data issues, routing
reasons, states, channels, severities, rejection reasons, fields), names
attributes and categories by their labels in ``config/catalog.yaml``
(``labels[0]``, ``label``) and writes numbers, prices and dates the Brazilian
way (``0,35``, ``R$ 1.234,56``, ``10/12/2026 14:30``). The texts are in
``pt_br``. A code without a wording shows a generic Portuguese text and is
logged as a warning: the screen never falls back to English.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import TypeVar
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from erp_product_content_ai.domain.catalog import (
    Attribute,
    CatalogRules,
    Completeness,
    DataIssue,
    IssueSeverity,
)
from erp_product_content_ai.domain.content import (
    ContentState,
    FindingSeverity,
    RejectionReason,
    RoutingReason,
    ValidationFinding,
)
from erp_product_content_ai.domain.shared import Channel, MessageParams, ParamValue
from erp_product_content_ai.interfaces.web.i18n import pt_br
from erp_product_content_ai.interfaces.web.i18n.pt_br import Wording

__all__ = ["Messages", "pt_br"]

log = logging.getLogger(__name__)
E = TypeVar("E", bound=Enum)

# ASSUMPTION: the reviewers work on Brasília time; the stamps are stored in UTC.
_TIME_ZONE = "America/Sao_Paulo"
# Findings whose message already quotes the evidence, or whose evidence is not
# text of the draft (the key of a cited attribute): no "Trecho" for them.
_QUOTED_IN_MESSAGE = frozenset(
    {
        "blocked_terms",
        "cited_attributes.not_in_product",
        "cited_attributes.not_used",
        "nbcal_promotion",
        "nbcal_similarity",
        "numbers_in_source",
        "title_format.forbidden_chars",
        "title_format.repeated_word",
    }
)


class Messages:
    """The Portuguese texts of the review queue, with the labels of the catalog."""

    def __init__(self, catalog: CatalogRules) -> None:
        self.catalog = catalog
        try:
            self.time_zone: ZoneInfo | None = ZoneInfo(_TIME_ZONE)
        except ZoneInfoNotFoundError:  # no time zone database: show the stored time
            self.time_zone = None

    # -- names ----------------------------------------------------------------------

    def attribute(self, key: ParamValue) -> str:
        """``labels[0]`` of the catalog; an unknown key written as words ("Capacidade")."""
        definition = self.catalog.attributes.get(str(key))
        if definition is not None:
            return definition.labels[0]
        return str(key).replace("_", " ").capitalize()

    def category(self, key: ParamValue) -> str:
        """The catalog ``label``; a category outside the catalog keeps its ERP name."""
        definition = self.catalog.categories.get(str(key))
        return definition.label if definition else str(key)

    def channel(self, value: ParamValue | Channel) -> str:
        try:
            channel = Channel(str(value))
        except ValueError:
            return self._missing("channel", str(value), pt_br.UNKNOWN_LABEL)
        return self._enum(pt_br.CHANNELS, channel)

    def field(self, name: ParamValue | None) -> str:
        if name is None or name == "":
            return "Todo o texto"  # the policy looked at every field
        return pt_br.FIELDS.get(str(name)) or self.attribute(name)

    def state(self, state: ContentState) -> str:
        return self._enum(pt_br.STATES, state)

    def done(self, state: ContentState) -> str:
        return pt_br.DONE.get(state) or self.state(state).capitalize()

    def severity(self, severity: FindingSeverity) -> str:
        return self._enum(pt_br.FINDING_SEVERITIES, severity)

    def issue_severity(self, severity: IssueSeverity) -> str:
        return self._enum(pt_br.ISSUE_SEVERITIES, severity)

    def rejection_reason(self, reason: RejectionReason) -> str:
        return self._enum(pt_br.REJECTION_REASONS, reason)

    @property
    def rejection_reasons(self) -> Mapping[RejectionReason, str]:
        return {r: self.rejection_reason(r) for r in RejectionReason}

    # -- numbers and dates -----------------------------------------------------------

    def number(self, value: ParamValue) -> str:
        """``0,35``, ``1800``, ``5,5``: decimal comma, no thousands separator (as in measures)."""
        if isinstance(value, str):
            return value
        if isinstance(value, float) and not value.is_integer():
            return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        return str(int(value))

    def price(self, value: ParamValue) -> str:
        """``R$ 1.234,56``."""
        amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        text = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
        return f"R$ {text}"

    def value(self, attribute: Attribute) -> str:
        """A source attribute as a Brazilian reader writes it: ``5,5 cm``, ``Sim``."""
        raw = attribute.value
        if isinstance(raw, bool):
            text = "Sim" if raw else "Não"
        elif isinstance(raw, int | float):
            text = self.number(raw)
        else:
            text = str(raw)
        return f"{text} {attribute.unit}" if attribute.unit else text

    def date_time(self, when: datetime) -> str:
        """``dd/mm/aaaa hh:mm``, on Brasília time."""
        local = when.astimezone(self.time_zone) if self.time_zone else when
        return local.strftime("%d/%m/%Y %H:%M")

    def seconds(self, value: float) -> str:
        return f"{round(value)} s"

    # -- messages ---------------------------------------------------------------------

    def finding(self, finding: ValidationFinding) -> str:
        return self._word(
            pt_br.FINDINGS,
            finding.message_code,
            finding.params,
            pt_br.UNKNOWN_FINDING.format(rule=finding.rule),
        )

    def finding_source(self, finding: ValidationFinding) -> str | None:
        """The research the rule comes from (e.g. ``R02-A1, A3, A32 (P3)``), if known."""
        source = finding.params.get("source")
        return str(source) if source else pt_br.FINDING_SOURCES.get(finding.message_code)

    def evidence(self, finding: ValidationFinding) -> str | None:
        """The excerpt of the text; None where the evidence is not text of the draft
        (the key of a cited attribute) or the message already quotes it."""
        if finding.message_code in _QUOTED_IN_MESSAGE:
            return None
        return finding.evidence

    def issue(self, issue: DataIssue) -> str:
        return self._word(pt_br.ISSUES, issue.message_code, issue.params, pt_br.UNKNOWN_ISSUE)

    def completeness(self, record: Completeness) -> str:
        """``Cadastro: 6 de 11 atributos esperados`` (ADR 0011, A.4)."""
        return pt_br.COMPLETENESS(len(record.filled), len(record.expected))

    def completeness_missing(self, record: Completeness) -> str:
        """The expected attributes the record lacks, by their labels; empty when none."""
        if not record.missing:
            return ""
        return pt_br.COMPLETENESS_MISSING(", ".join(self.attribute(k) for k in record.missing))

    def completeness_low(self) -> str:
        return pt_br.COMPLETENESS_LOW

    def approval_blocked(self) -> str:
        """RN-11: why an item with errors cannot be approved as it is."""
        return pt_br.APPROVAL_BLOCKED

    def approval_blocked_detail(self) -> str:
        return pt_br.APPROVAL_BLOCKED_DETAIL

    def reason(self, reason: RoutingReason) -> str:
        wording = pt_br.REASONS.get(reason.code)
        if wording is None:
            return self._missing("routing reason", reason.code.value, pt_br.UNKNOWN_REASON)
        return self._apply(wording, reason.code.value, reason.params, pt_br.UNKNOWN_REASON)

    # -- helpers ----------------------------------------------------------------------

    def _word(
        self, table: Mapping[str, Wording], code: str, params: MessageParams, fallback: str
    ) -> str:
        wording = table.get(code)
        if wording is None:
            return self._missing("message", code, fallback)
        return self._apply(wording, code, params, fallback)

    def _apply(self, wording: Wording, code: str, params: MessageParams, fallback: str) -> str:
        try:
            return wording(self, params)
        except (KeyError, ValueError) as exc:  # a parameter missing or unknown
            log.warning("message %r without the parameter it needs (%s): %s", code, exc, params)
            return fallback

    def _enum(self, table: Mapping[E, str], value: E) -> str:
        text = table.get(value)
        if text is None:
            return self._missing(type(value).__name__, str(value.value), pt_br.UNKNOWN_LABEL)
        return text

    @staticmethod
    def _missing(kind: str, code: str, fallback: str) -> str:
        log.warning("no Portuguese text for the %s %r (ADR 0010); showing %r", kind, code, fallback)
        return fallback
