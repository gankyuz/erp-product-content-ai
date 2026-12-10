"""SqliteContentRepository: the ContentRepository port on SQLite (T08, ADR 0005)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from erp_product_content_ai.application import ContentRepository
from erp_product_content_ai.domain.content import (
    ContentItem,
    ContentState,
    RejectionReason,
    ReviewStamp,
)
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.persistence import SqliteContentRepository
from erp_product_content_ai.infrastructure.persistence.sqlite_repository import (
    MIGRATIONS,
    SCHEMA_VERSION,
    NewerSchemaError,
    OutdatedQueueError,
)
from tests.builders import a_content_item, a_draft, a_product, policies_for
from tests.fakes import InMemoryContentRepository

S = ContentState
STAMP = ReviewStamp(
    reviewer="ana", decided_at=datetime(2026, 12, 6, 10, 0, tzinfo=UTC), review_seconds=12.5
)


@pytest.fixture
def repo(tmp_path: Path) -> SqliteContentRepository:
    return SqliteContentRepository.at(tmp_path / "review.db")


def _pending(sku: str, channel: Channel = Channel.SITE) -> ContentItem:
    product = a_product().with_sku(sku).priced_at(999.0).build()
    return (
        a_content_item().for_product(product).on_channel(channel).in_state(S.PENDING_REVIEW).build()
    )


def _items_in_every_state() -> list[ContentItem]:
    pending = a_content_item().in_state(S.PENDING_REVIEW).build()
    edit = a_draft().for_product(pending.product).with_text("title", "Caneca Aurora").build()
    return [
        *(a_content_item().in_state(s).build() for s in ContentState),
        a_content_item().with_extra_text("Suporta até 90 graus.").in_state(S.VALIDATED).build(),
        pending.approved(stamp=STAMP),
        pending.edited(edit, policies_for(Channel.SITE), stamp=STAMP),
        pending.rejected(RejectionReason.INVENTED_FACT, stamp=STAMP),
    ]


@pytest.mark.parametrize(
    "item",
    _items_in_every_state(),
    ids=lambda i: f"{i.state.value}{'-stamped' if i.review else ''}",
)
def test_every_state_goes_and_comes_back_whole(
    repo: SqliteContentRepository, item: ContentItem
) -> None:
    repo.save(item)
    assert repo.get(item.sku, item.channel) == item


def test_get_unknown_content_is_none(repo: SqliteContentRepository) -> None:
    assert repo.get("NADA", Channel.SITE) is None


def test_same_sku_on_two_channels_are_two_items(repo: SqliteContentRepository) -> None:
    site, email = _pending("A-1"), _pending("A-1", Channel.EMAIL)
    repo.save(site)
    repo.save(email)
    assert repo.get("A-1", Channel.SITE) == site
    assert repo.get("A-1", Channel.EMAIL) == email


def test_pending_lists_only_the_queue_in_arrival_order(any_repo: ContentRepository) -> None:
    repo = any_repo
    first, second, third = _pending("C-3"), _pending("A-1"), _pending("B-2")
    for item in (first, a_content_item().in_state(S.AUTO_APPROVED).build(), second, third):
        repo.save(item)
    assert [i.sku for i in repo.pending()] == ["C-3", "A-1", "B-2"]


def test_saving_again_replaces_the_item_and_keeps_its_place(
    repo: SqliteContentRepository,
) -> None:
    first, second = _pending("A-1"), _pending("B-2")
    repo.save(first)
    repo.save(second)
    repo.save(first)  # saved again, unchanged: still first
    assert [i.sku for i in repo.pending()] == ["A-1", "B-2"]
    repo.save(first.approved(stamp=STAMP))
    assert [i.sku for i in repo.pending()] == ["B-2"]
    stored = repo.get("A-1", Channel.SITE)
    assert stored is not None and stored.state == S.APPROVED and stored.review == STAMP


def test_items_survive_a_new_repository_on_the_same_file(tmp_path: Path) -> None:
    item = _pending("A-1")
    SqliteContentRepository.at(tmp_path / "q.db").save(item)
    assert SqliteContentRepository.at(tmp_path / "q.db").pending() == [item]


# --- schema migration ---------------------------------------------------------


def test_nothing_is_created_until_first_use(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "review.db"
    repo = SqliteContentRepository.at(path)
    assert not path.exists()
    assert repo.pending() == []
    assert path.exists()


def test_new_database_gets_the_current_schema(repo: SqliteContentRepository) -> None:
    assert repo.schema_version() == SCHEMA_VERSION == 2


def test_existing_database_file_without_schema_is_migrated(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    with closing_db(path) as db:  # a file someone created, version 0
        db.execute("CREATE TABLE notes (text TEXT)")
    repo = SqliteContentRepository.at(path)
    repo.save(_pending("A-1"))
    assert repo.schema_version() == SCHEMA_VERSION
    assert [i.sku for i in repo.pending()] == ["A-1"]


def test_migration_runs_once(repo: SqliteContentRepository) -> None:
    repo.save(_pending("A-1"))
    for _ in range(3):  # each operation checks the version and does not recreate the table
        assert [i.sku for i in repo.pending()] == ["A-1"]


def test_database_from_a_newer_program_is_refused_untouched(tmp_path: Path) -> None:
    path = tmp_path / "new.db"
    with closing_db(path) as db:
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    with pytest.raises(NewerSchemaError, match=f"schema version {SCHEMA_VERSION + 1}"):
        SqliteContentRepository.at(path).pending()
    with closing_db(path) as db:
        tables = db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    assert tables == []


def test_failed_operation_leaves_nothing_behind(repo: SqliteContentRepository) -> None:
    class Broken(Exception):
        pass

    with pytest.raises(Broken), repo._connect() as db:
        db.execute(
            "INSERT INTO content_items (sku, channel, state, item, created_at, updated_at) "
            "VALUES ('X', 'site', 'pending_review', '{}', '', '')"
        )
        raise Broken
    assert repo.get("X", Channel.SITE) is None


def _schema_1_queue(path: Path, *items: str) -> None:
    """A queue file as T08 wrote it: schema 1, routing reasons as plain strings."""
    with closing_db(path) as db:
        for statement in MIGRATIONS[0].split(";"):
            if statement.strip():
                db.execute(statement)
        db.execute("PRAGMA user_version = 1")
        for sku in items:
            item = _pending(sku).model_dump(mode="json")
            item["routing_reasons"] = ["price >= 500.0"]
            db.execute(
                "INSERT INTO content_items (sku, channel, state, item, created_at, updated_at) "
                "VALUES (?, 'site', 'pending_review', ?, '2026-12-06', '2026-12-06')",
                (sku, json.dumps(item)),
            )


def test_schema_1_queue_with_items_is_refused_in_portuguese_untouched(tmp_path: Path) -> None:
    path = tmp_path / "t08.db"
    _schema_1_queue(path, "A-1")
    with pytest.raises(OutdatedQueueError) as refused:
        SqliteContentRepository.at(path).pending()
    message = str(refused.value)
    assert "versão anterior" in message and "Recrie a fila" in message
    assert f"erp-content review demo-queue --db {path}" in message
    with closing_db(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM content_items").fetchone()[0] == 1


def test_empty_schema_1_queue_is_upgraded(tmp_path: Path) -> None:
    path = tmp_path / "empty.db"
    _schema_1_queue(path)
    repo = SqliteContentRepository.at(path)
    repo.save(_pending("A-1"))
    assert repo.schema_version() == SCHEMA_VERSION
    assert [i.sku for i in repo.pending()] == ["A-1"]


def test_routing_reasons_with_params_survive_the_round_trip(
    repo: SqliteContentRepository,
) -> None:
    item = _pending("A-1")
    assert item.routing_reasons  # priced above the review threshold
    repo.save(item)
    stored = repo.get("A-1", Channel.SITE)
    assert stored is not None and stored.routing_reasons == item.routing_reasons


def closing_db(path: Path) -> closing[sqlite3.Connection]:
    """An autocommit connection, closed at the end of the ``with`` block."""
    return closing(sqlite3.connect(path, isolation_level=None))


# --- publishable (RN-07) --------------------------------------------------------


@pytest.fixture(params=["sqlite", "in-memory"])
def any_repo(request: pytest.FixtureRequest, tmp_path: Path) -> ContentRepository:
    """The real adapter and the fake of tests/fakes honour the same port."""
    if request.param == "sqlite":
        return SqliteContentRepository.at(tmp_path / "review.db")
    return InMemoryContentRepository()


def test_rn07_publishable_lists_approved_edited_and_auto_approved_of_the_channel(
    any_repo: ContentRepository,
) -> None:
    repo = any_repo
    human = {S.PENDING_REVIEW, S.APPROVED, S.EDITED, S.REJECTED}  # priced to need review
    for state in ContentState:
        product = a_product().with_sku(f"S-{state.value}")
        product = product.priced_at(999.0) if state in human else product
        builder = a_content_item().in_state(state).for_product(product.build())
        repo.save(builder.build())
        repo.save(builder.on_channel(Channel.EMAIL).build())
    site = repo.publishable(Channel.SITE)
    assert [(i.sku, i.state) for i in site] == [
        ("S-auto_approved", S.AUTO_APPROVED),
        ("S-approved", S.APPROVED),
        ("S-edited", S.EDITED),
    ]
    assert {i.channel for i in repo.publishable(Channel.EMAIL)} == {Channel.EMAIL}
    assert repo.publishable(Channel.MARKETPLACE) == []
