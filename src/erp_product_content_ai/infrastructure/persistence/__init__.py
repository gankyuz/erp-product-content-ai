"""Storage of the review queue (SQLite, ADR 0005). The only user of `sqlite3`."""

from erp_product_content_ai.infrastructure.persistence.sqlite_repository import (
    SqliteContentRepository,
)

__all__ = ["SqliteContentRepository"]
