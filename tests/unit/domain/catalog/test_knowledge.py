"""Approved knowledge base: the domain side (ADR 0011, B; T18)."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from erp_product_content_ai.domain.catalog import (
    KnowledgeBase,
    KnowledgeEntry,
    KnowledgeScope,
    KnowledgeStatus,
)


def _entry(**changes: object) -> KnowledgeEntry:
    data: dict[str, object] = {
        "id": "K-ALI-MEL-02",
        "applies_to": KnowledgeScope(category="alimentos", product_types=("mel",)),
        "text": "O mel pode se apresentar líquido, cristalizado ou parcialmente cristalizado.",
        "source": "R08-A12",
        "status": KnowledgeStatus.APPROVED,
        "approved_by": "gankyuz",
        "approved_at": date(2026, 12, 11),
    }
    return KnowledgeEntry.model_validate({**data, **changes})


def test_an_entry_needs_its_source() -> None:
    with pytest.raises(ValidationError, match="research source"):
        _entry(source=" ")


@pytest.mark.parametrize("missing", ["approved_by", "approved_at"])
def test_an_approved_entry_needs_who_approved_it_and_when(missing: str) -> None:
    with pytest.raises(ValidationError, match="approved_by and approved_at"):
        _entry(**{missing: None})


def test_a_proposed_entry_needs_no_approval() -> None:
    assert _entry(status="proposto", approved_by=None, approved_at=None).status == "proposto"


def test_only_approved_entries_reach_the_domain() -> None:
    with pytest.raises(ValidationError, match="only approved"):
        KnowledgeBase(entries=(_entry(status="proposto"),))


def test_entries_apply_to_their_category_and_types() -> None:
    honey = _entry()
    whole_category = _entry(id="K-ALI-GERAL", applies_to={"category": "alimentos"})
    base = KnowledgeBase(entries=(honey, whole_category))
    assert base.for_product("alimentos", "mel") == [honey, whole_category]
    assert base.for_product("alimentos", "cafe") == [whole_category]
    assert base.for_product("alimentos", None) == [whole_category]
    assert base.for_product("cozinha", None) == []
