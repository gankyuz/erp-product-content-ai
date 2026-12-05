"""Catalog category keys (config/catalog.yaml)."""

from __future__ import annotations

from typing import NewType

CategoryKey = NewType("CategoryKey", str)
"""Key of a catalog category (``"cozinha"``), as opposed to its ERP label.

A product whose ERP category is unknown keeps its cleaned name instead of a
key, so ``Product.category`` stays ``str``.
"""
