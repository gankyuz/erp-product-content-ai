"""Validation findings and reports (stage 4)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from erp_product_content_ai.domain.shared import Channel, Sku


class FindingSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class ValidationFinding(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule: str  # business rule id, e.g. "RN-02"
    check: str  # validator name, e.g. "numbers_in_source"
    severity: FindingSeverity
    field: str | None = None
    message: str
    evidence: str | None = None  # offending text excerpt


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
