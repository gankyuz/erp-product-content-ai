"""`erp-content review demo-queue` (T08): fills the SQLite queue without a model."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from erp_product_content_ai.domain.content import ContentState
from erp_product_content_ai.infrastructure.persistence import SqliteContentRepository
from erp_product_content_ai.infrastructure.persistence.sqlite_repository import MIGRATIONS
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


def _schema_1_file(path: Path) -> None:
    """A queue file left by the T08 version: schema 1 with one item."""
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        for statement in MIGRATIONS[0].split(";"):
            if statement.strip():
                db.execute(statement)
        db.execute("PRAGMA user_version = 1")
        db.execute(
            "INSERT INTO content_items (sku, channel, state, item, created_at, updated_at) "
            "VALUES ('A-1', 'site', 'pending_review', '{}', '2026-12-06', '2026-12-06')"
        )


@pytest.mark.parametrize("command", [["demo-queue"], ["serve", "--port", "0"]])
def test_old_queue_file_is_refused_with_a_message_in_portuguese(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    db = tmp_path / "review.db"
    _schema_1_file(db)
    with pytest.raises(SystemExit) as exit_info:
        main(["review", *command, "--db", str(db)])
    assert exit_info.value.code == 2
    err = capsys.readouterr().err
    assert "Recrie a fila" in err and "apague o arquivo" in err
