"""``ContentRepository`` on SQLite for the review queue (ADR 0005).  Task: T08.

One row per content (SKU + channel). The whole ``ContentItem`` (product, draft,
report, state, edited draft, rejection reason, review stamp) is stored as the
JSON of the aggregate, and read back through its validation, so a row that
breaks a rule of the aggregate fails on read instead of entering the queue.
``state`` is also a column, to find the queue without reading every item.

Order: ``pending()`` and ``publishable(channel)`` return the items in the
order they first arrived (``id``); saving an item again keeps its place.

Schema migrations: ``PRAGMA user_version`` holds the schema version; each
entry of ``MIGRATIONS`` takes the database one version up, in a transaction.
A database from a newer version of the program is refused, not touched.

Schema 2 (T17, ADR 0010): findings, data issues and routing reasons gained a
code and parameters, so the screens word them in Portuguese. Items saved by
schema 1 have none of them and cannot be completed without generating the text
again, so a schema-1 queue that has items is refused (``OutdatedQueueError``,
with a message in Portuguese asking to recreate it); an empty one is upgraded.
The only queue so far is the demo queue, which ``erp-content review
demo-queue`` recreates.
A connection is opened per operation, so the repository can be shared by the
threads of the web server.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from erp_product_content_ai.domain.content import PUBLISHABLE, ContentItem, ContentState
from erp_product_content_ai.domain.shared import Channel, Sku

MIGRATIONS: tuple[str, ...] = (
    # 1: content items of the review queue (T08)
    """
    CREATE TABLE content_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT NOT NULL,
        channel TEXT NOT NULL,
        state TEXT NOT NULL,
        item TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (sku, channel)
    );
    CREATE INDEX content_items_by_state ON content_items (state, id);
    CREATE INDEX content_items_by_channel ON content_items (channel, state, id);
    """,
    # 2: items with message codes and parameters (T17). The table is the same; what
    # changed is the JSON of the item, so schema-1 items are refused (REBUILD_BELOW).
    """
    -- no change to the tables
    """,
)
SCHEMA_VERSION = len(MIGRATIONS)
# Items saved below this version cannot be read by this program (see the module docstring).
REBUILD_BELOW = 2


class NewerSchemaError(RuntimeError):
    """The database was written by a newer version of the program."""


class OutdatedQueueError(RuntimeError):
    """The queue holds items saved by an older schema that this program cannot read.

    The message is shown to the person who runs the command, in Portuguese (ADR 0010).
    """

    def __init__(self, path: Path, version: int) -> None:
        self.path = path
        self.version = version
        super().__init__(
            f"A fila de revisão em {path} foi criada por uma versão anterior do programa "
            f"(esquema {version}; esta versão usa o esquema {SCHEMA_VERSION}) e não pode ser "
            "lida: os achados e motivos agora são guardados com código e parâmetros, para "
            "aparecerem em português. Recrie a fila: apague o arquivo e rode "
            f"`erp-content review demo-queue --db {path}`."
        )


class SqliteContentRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    @classmethod
    def at(cls, path: str | Path) -> SqliteContentRepository:
        """Repository in the database file at ``path``. Nothing is opened until first use."""
        return cls(Path(path))

    # -- port -----------------------------------------------------------------

    def save(self, item: ContentItem) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as db:
            db.execute(
                """
                INSERT INTO content_items (sku, channel, state, item, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (sku, channel) DO UPDATE SET
                    state = excluded.state,
                    item = excluded.item,
                    updated_at = excluded.updated_at
                """,
                (item.sku, item.channel.value, item.state.value, item.model_dump_json(), now, now),
            )

    def get(self, sku: Sku, channel: Channel) -> ContentItem | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT item FROM content_items WHERE sku = ? AND channel = ?",
                (sku, channel.value),
            ).fetchone()
        return None if row is None else ContentItem.model_validate_json(row[0])

    def pending(self) -> list[ContentItem]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT item FROM content_items WHERE state = ? ORDER BY id",
                (ContentState.PENDING_REVIEW.value,),
            ).fetchall()
        return [ContentItem.model_validate_json(row[0]) for row in rows]

    def publishable(self, channel: Channel) -> list[ContentItem]:
        states = sorted(s.value for s in PUBLISHABLE)
        marks = ", ".join("?" for _ in states)
        with self._connect() as db:
            rows = db.execute(
                f"SELECT item FROM content_items WHERE channel = ? AND state IN ({marks}) "
                "ORDER BY id",
                (channel.value, *states),
            ).fetchall()
        return [ContentItem.model_validate_json(row[0]) for row in rows]

    # -- schema ---------------------------------------------------------------

    def schema_version(self) -> int:
        with self._connect() as db:
            return _user_version(db)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """A migrated connection; commits on success, rolls back on error."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            _migrate(db, self.path)
            db.execute("BEGIN")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")


def _user_version(db: sqlite3.Connection) -> int:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    return int(version)


def _has_items(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT 1 FROM content_items LIMIT 1").fetchone() is not None


def _migrate(db: sqlite3.Connection, path: Path) -> None:
    db.execute("BEGIN IMMEDIATE")  # one writer migrates; the others wait and see it done
    try:
        version = _user_version(db)
        if version > SCHEMA_VERSION:
            raise NewerSchemaError(
                f"{path} has schema version {version}; this program knows up to "
                f"{SCHEMA_VERSION}. Update the program or use another database file."
            )
        if 0 < version < REBUILD_BELOW and _has_items(db):
            raise OutdatedQueueError(path, version)
        for number in range(version, SCHEMA_VERSION):
            for statement in MIGRATIONS[number].split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute(f"PRAGMA user_version = {number + 1}")
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")
