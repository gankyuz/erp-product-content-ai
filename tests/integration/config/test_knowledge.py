"""config/knowledge/: only approved entries load; a bad entry is refused (ADR 0011, B; T18)."""

from __future__ import annotations

from pathlib import Path

import pytest

from erp_product_content_ai.domain.catalog import KnowledgeStatus
from erp_product_content_ai.domain.content import BlockedTerms
from erp_product_content_ai.infrastructure.config import (
    CONFIG_DIR,
    KnowledgeError,
    check_knowledge,
    load_catalog_rules,
    load_knowledge,
)
from erp_product_content_ai.interfaces.cli.main import main

CATALOG = load_catalog_rules()
APPROVED_IN_ADR_0012 = {
    "K-ALI-MEL-01",
    "K-ALI-MEL-02",
    "K-ALI-MEL-03",
    "K-ALI-MEL-04",
    "K-ALI-MEL-05",
    "K-ALI-CAFE-01",
    "K-ALI-CAFE-04",
    "K-ALI-CHOC-01",
}
GOOD = """\
  - id: K-ALI-MEL-02
    applies_to: {category: alimentos, product_types: [mel]}
    text: O mel pode se apresentar líquido, cristalizado ou parcialmente cristalizado.
    source: R08-A12
    status: aprovado
    approved_by: gankyuz
    approved_at: 2026-12-11
"""


def _base(tmp_path: Path, entries: str) -> Path:
    folder = tmp_path / "knowledge"
    folder.mkdir()
    (folder / "alimentos.yaml").write_text("entries:\n" + entries, encoding="utf-8")
    return tmp_path


def test_the_real_base_has_the_entries_approved_in_adr_0012(blocked: BlockedTerms) -> None:
    base = load_knowledge(CONFIG_DIR, blocked, CATALOG)
    assert {e.id for e in base.entries} == APPROVED_IN_ADR_0012
    for entry in base.entries:
        assert (entry.approved_by, str(entry.approved_at)) == ("gankyuz", "2026-12-11")
        assert entry.source.startswith("R08-A")
    honey = [e.id for e in base.for_product("alimentos", "mel")]
    assert honey == [f"K-ALI-MEL-0{i}" for i in range(1, 6)]


def test_a_proposed_entry_is_listed_but_not_delivered(
    tmp_path: Path, blocked: BlockedTerms
) -> None:
    proposed = GOOD.replace("K-ALI-MEL-02", "K-ALI-MEL-09").replace(
        "status: aprovado", "status: proposto"
    )
    config = _base(tmp_path, GOOD + proposed)
    report = check_knowledge(config, blocked, CATALOG)
    assert report.ok
    assert [e.id for e in report.with_status(KnowledgeStatus.PROPOSED)] == ["K-ALI-MEL-09"]
    assert [e.id for e in load_knowledge(config, blocked, CATALOG).entries] == ["K-ALI-MEL-02"]


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (("O mel pode", "O mel puro pode"), "blocked term 'mel puro'"),
        (
            ("O mel pode se apresentar", "Rico em antioxidantes, o mel pode se apresentar"),
            "antioxidantes",
        ),
        (("source: R08-A12", "source: ''"), "research source"),
        (("approved_by: gankyuz", "approved_by: ''"), "approved_by and approved_at"),
        (("product_types: [mel]", "product_types: [azeite]"), "unknown product types"),
        (("category: alimentos", "category: cozinha"), "in the file of 'alimentos'"),
    ],
)
def test_a_bad_entry_is_refused(
    tmp_path: Path, blocked: BlockedTerms, change: tuple[str, str], problem: str
) -> None:
    config = _base(tmp_path, GOOD.replace(*change))
    report = check_knowledge(config, blocked, CATALOG)
    assert len(report.problems) >= 1 and problem in report.problems[0], report.problems
    with pytest.raises(KnowledgeError, match="K-ALI-MEL-02"):
        load_knowledge(config, blocked, CATALOG)


def test_a_rejected_entry_is_not_checked_for_blocked_terms(
    tmp_path: Path, blocked: BlockedTerms
) -> None:
    rejected = GOOD.replace("O mel pode", "O mel puro pode").replace(
        "status: aprovado", "status: rejeitado"
    )
    assert check_knowledge(_base(tmp_path, rejected), blocked, CATALOG).ok


def test_a_repeated_id_is_refused(tmp_path: Path, blocked: BlockedTerms) -> None:
    report = check_knowledge(_base(tmp_path, GOOD + GOOD), blocked, CATALOG)
    assert report.problems == ("K-ALI-MEL-02: repeated id",)


def test_knowledge_check_command_lists_the_base(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["knowledge", "check"]) == 0
    out = capsys.readouterr().out
    assert "aprovado: 8" in out and "knowledge base ok" in out
