"""Fluent product query (ADR 0009, 7.4): which products a use case works on.

    query = (
        ProductQuery.all()
        .active()
        .only_missing_description()
        .in_categories("moda", "cosmeticos")
        .limit(50)
    )
    products = product_source.fetch(query)

A value object of the application layer, independent of Odoo: each adapter
translates it (``OdooProductSource`` builds an Odoo domain filter). Immutable;
invalid arguments fail at the call that receives them.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Self

from erp_product_content_ai.domain.catalog import RawProduct


@dataclass(frozen=True)
class ProductQuery:
    only_active: bool = False
    missing_description_only: bool = False
    categories: tuple[str, ...] = ()  # catalog keys or ERP labels; empty = any
    max_products: int | None = None

    @classmethod
    def all(cls) -> Self:
        return cls()

    def active(self) -> Self:
        return replace(self, only_active=True)

    def only_missing_description(self) -> Self:
        """Products with no description yet: the gap the pipeline fills (SPEC §1)."""
        return replace(self, missing_description_only=True)

    def in_categories(self, *categories: str) -> Self:
        names = tuple(" ".join(c.split()) for c in categories)
        if not names or any(not n for n in names):
            raise ValueError("in_categories() needs at least one non-empty category")
        merged = tuple(dict.fromkeys((*self.categories, *names)))
        return replace(self, categories=merged)

    def limit(self, max_products: int) -> Self:
        if max_products < 1:
            raise ValueError(f"limit() must be at least 1, got {max_products}")
        return replace(self, max_products=max_products)

    def matches(self, product: RawProduct) -> bool:
        """Filter for in-memory sources. ``limit`` is applied by the source.

        Categories are compared with the product's ERP category ignoring case and
        extra spaces; translating catalog keys to ERP labels is the adapter's job.
        """
        if self.only_active and not product.active:
            return False
        if self.missing_description_only and (product.existing_description or "").strip():
            return False
        if self.categories:
            wanted = {c.casefold() for c in self.categories}
            return " ".join(product.category.split()).casefold() in wanted
        return True
