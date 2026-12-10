"""Validation findings and reports (stage 4)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from erp_product_content_ai.domain.shared import Channel, MessageParams, Sku, message_code


class FindingSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


# Every message code (``check`` or ``check.case``, see ``ValidationFinding.message_code``)
# that a policy or the fidelity judge can emit. Interfaces word each one (ADR 0010).
FINDING_MESSAGE_CODES: frozenset[str] = frozenset(
    {
        "blocked_terms",
        "cited_attributes.not_in_product",
        "cited_attributes.not_used",
        "duplicate_meta_description",
        "fidelity_judge",
        "lengths.over_limit",
        "lengths.bullets_total",
        "lengths.meta_empty",
        "lengths.meta_few_words",
        "lengths.meta_hard_max",
        "materials_in_source",
        "nbcal_notice",
        "nbcal_promotion",
        "nbcal_similarity",
        "numbers_in_source",
        "title_format.forbidden_chars",
        "title_format.repeated_word",
        "title_format.all_caps",
    }
)


class ValidationFinding(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule: str  # business rule id, e.g. "RN-02"
    check: str  # validator name, e.g. "numbers_in_source"
    severity: FindingSeverity
    field: str | None = None
    message: str  # technical text in English, for logs and tests; not shown on screens
    evidence: str | None = None  # offending text excerpt
    # The values behind ``message`` (ADR 0010), e.g. {"field": "bullets", "size": 6, "max": 5}.
    params: MessageParams = Field(default_factory=dict)

    @property
    def message_code(self) -> str:
        """``check`` or ``check.case``: one of ``FINDING_MESSAGE_CODES``."""
        return message_code(self.check, self.params)


class ValidationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    sku: Sku
    channel: Channel
    findings: list[ValidationFinding] = Field(default_factory=list)

    @property
    def errors(self) -> list[ValidationFinding]:
        return [f for f in self.findings if f.severity == FindingSeverity.ERROR]

    @property
    def warnings(self) -> list[ValidationFinding]:
        return [f for f in self.findings if f.severity == FindingSeverity.WARNING]

    @property
    def passed(self) -> bool:
        return not self.errors
