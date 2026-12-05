"""Fidelity judge on Groq (ADR 0006).  Task: T06."""

from __future__ import annotations

from typing import TYPE_CHECKING

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft, ValidationFinding

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings


class GroqFidelityJudge:
    """Second model call with its own prompt: points out claims with no basis in the
    attributes, at ``warning`` level (RN-05 sends them to the queue)."""

    def __init__(self, model: str) -> None:
        self.model = model

    @classmethod
    def from_settings(cls, settings: Settings) -> GroqFidelityJudge:
        return cls(settings.require_llm_judge_model())

    def judge(self, product: Product, draft: ContentDraft) -> list[ValidationFinding]:
        raise NotImplementedError("T06")
