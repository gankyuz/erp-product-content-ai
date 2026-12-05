from __future__ import annotations

from erp_product_content_ai.domain.content import ReviewDecision, ReviewRecord
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.generation import FakeGenerator
from tests.builders import a_product


def test_rn01_blocking_issue_prevents_generation() -> None:
    assert a_product().build().ready_for_generation
    blocked = a_product().with_blocking_issue("missing_attribute", field="material").build()
    assert not blocked.ready_for_generation


def test_rn01_warning_issue_does_not_block() -> None:
    assert a_product().with_issue("unit_guessed").build().ready_for_generation


def test_publishable_depends_on_decision() -> None:
    mug = a_product().build()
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
