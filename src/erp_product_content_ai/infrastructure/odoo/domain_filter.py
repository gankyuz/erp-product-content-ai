"""Fluent builder for Odoo search domains (ADR 0009, 7.4), isolated in the Odoo adapter.

    OdooDomain().where("active", "=", True).and_where("categ_id", "in", [3, 4]).build()
    # [["active", "=", True], ["categ_id", "in", [3, 4]]]

Only implicit AND of conditions (Odoo's default between terms, R04). Immutable;
``build()`` returns a fresh list ready for ``search``/``search_read``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Self


@dataclass(frozen=True)
class OdooDomain:
    conditions: tuple[tuple[str, str, Any], ...] = ()

    def where(self, field: str, operator: str, value: Any) -> Self:
        """First condition. Use ``and_where`` for the next ones."""
        if self.conditions:
            raise ValueError("where() starts the domain; add more conditions with and_where()")
        return self._add(field, operator, value)

    def and_where(self, field: str, operator: str, value: Any) -> Self:
        if not self.conditions:
            raise ValueError("and_where() needs a where() first")
        return self._add(field, operator, value)

    def _add(self, field: str, operator: str, value: Any) -> Self:
        if not field.strip() or not operator.strip():
            raise ValueError(
                f"a condition needs a field and an operator, got {field!r} {operator!r}"
            )
        return replace(self, conditions=(*self.conditions, (field, operator, value)))

    def build(self) -> list[list[Any]]:
        """The domain as sent over XML-RPC. Empty means every record."""
        return [[field, operator, value] for field, operator, value in self.conditions]
