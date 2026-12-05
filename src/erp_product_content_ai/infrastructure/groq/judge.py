"""Fidelity judge on Groq (ADR 0006).  Task: T06."""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ContentDraft, ValidationFinding


class GroqFidelityJudge:
    """Second model call with its own prompt: points out claims with no basis in the
    attributes, at ``warning`` level (RN-05 sends them to the queue)."""

    def __init__(self, model: str) -> None:
        self.model = model

    def judge(self, product: Product, draft: ContentDraft) -> list[ValidationFinding]:
        raise NotImplementedError("T06")
