"""Content -> Odoo 18 e-commerce fields (ADR 0004, R04).

Only these fields receive generated content. ``description_sale`` is copied to
sales orders and invoices (R04-A16, A17), so the pipeline never writes it.
How the draft parts are joined into each field is decided by T09.
"""

from __future__ import annotations

from types import MappingProxyType

from erp_product_content_ai.domain.content import ContentDraft

# Odoo field -> ContentDraft fields it is built from (ADR 0004 table).
ECOMMERCE_FIELDS: MappingProxyType[str, tuple[str, ...]] = MappingProxyType(
    {
        "description_ecommerce": ("short_description", "bullets"),
        "website_description": ("long_description",),
        "website_meta_title": ("meta_title",),
        "website_meta_description": ("meta_description",),
    }
)

NEVER_WRITTEN: frozenset[str] = frozenset({"description_sale"})


def source_fields() -> frozenset[str]:
    """Every ``ContentDraft`` field that ends up in some e-commerce field."""
    fields = {f for parts in ECOMMERCE_FIELDS.values() for f in parts}
    unknown = fields - set(ContentDraft.model_fields)
    if unknown:  # guards the table above against renames in ContentDraft
        raise ValueError(f"ECOMMERCE_FIELDS cites unknown draft fields: {sorted(unknown)}")
    return frozenset(fields)
