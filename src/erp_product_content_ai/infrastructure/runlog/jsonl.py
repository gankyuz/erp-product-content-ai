"""``RunLog`` as one JSON line per model call (ADR 0006).  Task: T11."""

from __future__ import annotations

from pathlib import Path

from erp_product_content_ai.application import ModelCall


class JsonlRunLog:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    @classmethod
    def at(cls, directory: str | Path) -> JsonlRunLog:
        """Log in ``directory``. Nothing is written until the first call is recorded."""
        return cls(Path(directory))

    def record(self, call: ModelCall) -> None:
        raise NotImplementedError("T11")
