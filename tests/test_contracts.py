from __future__ import annotations

from erp_product_content_ai.contracts import (
    Channel,
    DataIssue,
    IssueSeverity,
    NormalizedProduct,
    ReviewDecision,
    ReviewRecord,
)
from erp_product_content_ai.generate import FakeGenerator


def test_rn01_blocking_issue_prevents_generation(mug: NormalizedProduct) -> None:
    assert mug.ready_for_generation
    mug.issues.append(
        DataIssue(
            code="missing_attribute", field="material", message="x", severity=IssueSeverity.BLOCKING
        )
    )
    assert not mug.ready_for_generation


def test_rn01_warning_issue_does_not_block(mug: NormalizedProduct) -> None:
    mug.issues.append(DataIssue(code="unit_guessed", message="x", severity=IssueSeverity.WARNING))
    assert mug.ready_for_generation


def test_publishable_depends_on_decision(mug: NormalizedProduct) -> None:
    content = FakeGenerator().generate(mug, Channel.SITE)
    edited = content.model_copy(update={"title": "Novo título"})

    def rec(decision: ReviewDecision) -> ReviewRecord:
        return ReviewRecord(
            sku=mug.sku, channel=Channel.SITE, decision=decision, original=content, edited=edited
        )

    assert rec(ReviewDecision.AUTO_APPROVED).publishable == content
    assert rec(ReviewDecision.APPROVED).publishable == content
    assert rec(ReviewDecision.EDITED).publishable == edited
    assert rec(ReviewDecision.PENDING).publishable is None
    assert rec(ReviewDecision.REJECTED).publishable is None
