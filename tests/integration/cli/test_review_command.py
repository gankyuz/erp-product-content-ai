"""`erp-content review demo-queue` (T08): fills the SQLite queue without a model."""

from __future__ import annotations

from pathlib import Path

import pytest

from erp_product_content_ai.domain.content import ContentState
from erp_product_content_ai.infrastructure.persistence import SqliteContentRepository
from erp_product_content_ai.interfaces.cli.main import main

pytest.importorskip("faker")


def test_demo_queue_fills_the_database_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env here
    db = tmp_path / "data" / "review.db"
    assert main(["review", "demo-queue", "--db", str(db), "--items", "12"]) == 0
    out = capsys.readouterr().out
    assert "12 items" in out and "No model was called" in out
    pending = SqliteContentRepository.at(db).pending()
    assert pending and all(i.state == ContentState.PENDING_REVIEW for i in pending)
    assert any(i.report and i.report.errors for i in pending)
    assert any(i.report and i.report.warnings and not i.report.errors for i in pending)


def test_demo_queue_refuses_zero_items(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["review", "demo-queue", "--db", str(tmp_path / "q.db"), "--items", "0"])
    assert exit_info.value.code == 2


def test_review_needs_a_subcommand() -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["review"])
    assert exit_info.value.code == 2
