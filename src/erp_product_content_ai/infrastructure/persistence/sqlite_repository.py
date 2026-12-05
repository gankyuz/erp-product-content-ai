"""``ContentRepository`` on SQLite for the review queue (ADR 0005).  Task: T08."""

from __future__ import annotations

from pathlib import Path

from erp_product_content_ai.domain.content import ContentItem
from erp_product_content_ai.domain.shared import Channel, Sku


class SqliteContentRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    @classmethod
    def at(cls, path: str | Path) -> SqliteContentRepository:
        """Repository in the database file at ``path``. Nothing is opened until first use."""
        return cls(Path(path))

    def save(self, item: ContentItem) -> None:
        raise NotImplementedError("T08")

    def get(self, sku: Sku, channel: Channel) -> ContentItem | None:
        raise NotImplementedError("T08")

    def pending(self) -> list[ContentItem]:
        raise NotImplementedError("T08")
