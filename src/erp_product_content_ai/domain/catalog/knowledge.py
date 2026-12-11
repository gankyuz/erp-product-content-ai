"""Approved knowledge base (ADR 0011, B): general facts about a type of product.

An entry is a sentence or two in Portuguese, with its research source and the
approval of the person in charge. Only ``aprovado`` entries reach the domain
(``KnowledgeBase``); ``infrastructure/config`` checks the rest when loading
(source present, no blocked term, approval complete) and refuses what fails.
Used by the generator and the fidelity checks from T19 on.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class KnowledgeStatus(StrEnum):
    PROPOSED = "proposto"
    APPROVED = "aprovado"
    REJECTED = "rejeitado"


class KnowledgeScope(BaseModel):
    """Where an entry applies: a category and, optionally, some of its product types."""

    model_config = ConfigDict(frozen=True)

    category: str
    product_types: tuple[str, ...] = ()  # empty = the whole category


class KnowledgeEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str  # e.g. "K-ALI-MEL-01"
    applies_to: KnowledgeScope
    text: str = Field(min_length=1)
    source: str  # research finding, e.g. "R08-A12"
    status: KnowledgeStatus = KnowledgeStatus.PROPOSED
    approved_by: str | None = None
    approved_at: date | None = None

    @model_validator(mode="after")
    def _approval_is_complete(self) -> KnowledgeEntry:
        if not self.source.strip():
            raise ValueError(f"{self.id}: an entry needs its research source")
        if self.status == KnowledgeStatus.APPROVED and not (
            self.approved_by and self.approved_by.strip() and self.approved_at
        ):
            raise ValueError(f"{self.id}: an approved entry needs approved_by and approved_at")
        return self

    def applies(self, category: str, product_type: str | None) -> bool:
        scope = self.applies_to
        if scope.category != category:
            return False
        return not scope.product_types or product_type in scope.product_types


class KnowledgeBase(BaseModel):
    """The approved entries only (ADR 0011, B.3)."""

    model_config = ConfigDict(frozen=True)

    entries: tuple[KnowledgeEntry, ...] = ()

    @model_validator(mode="after")
    def _only_approved(self) -> KnowledgeBase:
        pending = [e.id for e in self.entries if e.status != KnowledgeStatus.APPROVED]
        if pending:
            raise ValueError(f"only approved entries reach the domain; not approved: {pending}")
        return self

    def for_product(self, category: str, product_type: str | None) -> list[KnowledgeEntry]:
        return [e for e in self.entries if e.applies(category, product_type)]
