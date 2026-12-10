"""Resolve the ERP category to a catalog key.

Accepted: the key (``"cozinha"``) or the catalog label (``"Casa e cozinha"``),
ignoring case and extra spaces (``CatalogRules.category_key``). Odoo names
categories by their full path, ``"Parent / Child"`` (R04-A13), so when the
whole name is unknown each segment is tried from the most specific to the
most general: ``"All / Moda"`` -> ``moda``.

An unknown category keeps its cleaned name, produces ``unknown_category``
(warning) and is checked against ``default_required`` only.
"""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import CatalogRules, DataIssue
from erp_product_content_ai.domain.catalog.issues import IssueCode, issue

_PATH_SEPARATOR = "/"  # complete_name is "Parent / Child" (R04-A13)


def resolve_category(name: str, catalog: CatalogRules) -> tuple[str, DataIssue | None]:
    """Return the category key, or the cleaned name and an ``unknown_category`` issue."""
    cleaned = " ".join(name.split())
    key = catalog.category_key(cleaned)
    if key is not None:
        return key, None
    segments = cleaned.split(_PATH_SEPARATOR)
    if len(segments) > 1:
        for segment in reversed(segments):
            key = catalog.category_key(segment)
            if key is not None:
                return key, None
    return cleaned, issue(
        IssueCode.UNKNOWN_CATEGORY,
        f"category {cleaned!r} is not in the catalog; checking only {catalog.default_required}",
        field="category",
        params={"category": cleaned, "required": ",".join(catalog.default_required)},
    )
