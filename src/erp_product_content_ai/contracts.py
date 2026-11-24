"""Shared contracts between pipeline stages.

This module is the single source of truth for data exchanged between modules.
Changing it requires an ADR in docs/decisions/ (see CLAUDE.md).
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

AttributeValue = str | int | float | bool


# --------------------------------------------------------------------------- #
# Stage 1 — extraction
# --------------------------------------------------------------------------- #


class RawProduct(BaseModel):
    """Product as it comes from the ERP, before any cleanup."""

    source_id: int
    sku: str
    name: str
    category: str
    price: float
    active: bool = True
    attributes: dict[str, AttributeValue | None] = Field(default_factory=dict)
    existing_description: str | None = None
    image_urls: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Stage 2 — normalization
# --------------------------------------------------------------------------- #


class IssueSeverity(StrEnum):
    BLOCKING = "blocking"  # RN-01: product does not go to generation
    WARNING = "warning"


class DataIssue(BaseModel):
    code: str  # e.g. "missing_attribute", "contradictory_size", "unit_unknown"
    field: str | None = None
    message: str
    severity: IssueSeverity


class NormalizedAttribute(BaseModel):
    key: str  # snake_case, e.g. "material", "largura"
    value: AttributeValue
    unit: str | None = None  # canonical unit: "cm", "kg", "ml", ...

    def as_text(self) -> str:
        return f"{self.value} {self.unit}" if self.unit else str(self.value)


class NormalizedProduct(BaseModel):
    source_id: int
    sku: str
    name: str
    category: str
    price: float
    attributes: list[NormalizedAttribute] = Field(default_factory=list)
    issues: list[DataIssue] = Field(default_factory=list)

    @property
    def ready_for_generation(self) -> bool:
        """RN-01."""
        return not any(i.severity == IssueSeverity.BLOCKING for i in self.issues)

    def attribute(self, key: str) -> NormalizedAttribute | None:
        return next((a for a in self.attributes if a.key == key), None)


# --------------------------------------------------------------------------- #
# Stage 3 — generation
# --------------------------------------------------------------------------- #


class Channel(StrEnum):
    SITE = "site"
    MARKETPLACE = "marketplace"
    EMAIL = "email"


class GeneratedContent(BaseModel):
    sku: str
    channel: Channel
    title: str
    short_description: str
    long_description: str
    bullets: list[str] = Field(default_factory=list)
    meta_title: str
    meta_description: str
    keywords: list[str] = Field(default_factory=list)
    cited_attributes: list[str] = Field(
        default_factory=list,
        description="Attribute keys the model claims to have used. Checked by RN-02.",
    )
    model: str
    prompt_version: str
    generated_at: datetime
    input_tokens: int = 0
    output_tokens: int = 0

    def all_text(self) -> str:
        parts = [
            self.title,
            self.short_description,
            self.long_description,
            *self.bullets,
            self.meta_title,
            self.meta_description,
        ]
        return "\n".join(parts)


# --------------------------------------------------------------------------- #
# Stage 4 — validation
# --------------------------------------------------------------------------- #


class FindingSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class ValidationFinding(BaseModel):
    rule: str  # business rule id, e.g. "RN-02"
    check: str  # validator name, e.g. "numbers_in_source"
    severity: FindingSeverity
    field: str | None = None
    message: str
    evidence: str | None = None  # offending text excerpt


class ValidationReport(BaseModel):
    sku: str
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


# --------------------------------------------------------------------------- #
# Stages 5–6 — routing and review
# --------------------------------------------------------------------------- #


class ReviewDecision(StrEnum):
    AUTO_APPROVED = "auto_approved"
    PENDING = "pending"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"


class RejectionReason(StrEnum):
    INVENTED_FACT = "invented_fact"
    WRONG_TONE = "wrong_tone"
    GENERIC_TEXT = "generic_text"
    BAD_SOURCE_DATA = "bad_source_data"
    POLICY_VIOLATION = "policy_violation"
    OTHER = "other"


class ReviewRecord(BaseModel):
    sku: str
    channel: Channel
    decision: ReviewDecision
    routing_reasons: list[str] = Field(default_factory=list)  # why it went to the queue
    original: GeneratedContent
    edited: GeneratedContent | None = None
    rejection_reason: RejectionReason | None = None
    reviewer: str | None = None
    review_seconds: float | None = None
    decided_at: datetime | None = None

    @property
    def publishable(self) -> GeneratedContent | None:
        if self.decision in (ReviewDecision.AUTO_APPROVED, ReviewDecision.APPROVED):
            return self.original
        if self.decision == ReviewDecision.EDITED:
            return self.edited
        return None


# --------------------------------------------------------------------------- #
# Stage 7 — publication
# --------------------------------------------------------------------------- #


class PublishResult(BaseModel):
    sku: str
    channel: Channel
    dry_run: bool
    success: bool
    before: dict[str, str | None] = Field(default_factory=dict)
    after: dict[str, str | None] = Field(default_factory=dict)
    error: str | None = None
