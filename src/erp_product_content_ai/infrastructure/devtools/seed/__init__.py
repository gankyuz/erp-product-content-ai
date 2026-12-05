"""Synthetic catalog for the development Odoo (T02, ADR 0007).

Generates products from config/catalog.yaml with Faker (optional `seed` extra),
plants labeled problems on purpose and writes the manifest. Writing to Odoo
goes through `erp.write_catalog`, never directly.
"""

from erp_product_content_ai.infrastructure.devtools.seed.generator import (
    DEFAULT_PRODUCTS,
    DEFAULT_SEED,
    MAX_PRODUCTS,
    MIN_PRODUCTS,
    check_kinds,
    generate_catalog,
)
from erp_product_content_ai.infrastructure.devtools.seed.manifest import (
    build_manifest,
    write_manifest,
)
from erp_product_content_ai.infrastructure.devtools.seed.models import (
    DIRT_TARGETS,
    ContradictionKind,
    DirtKind,
    DirtLabel,
    SeedCatalog,
    SeedProduct,
)

__all__ = [
    "DEFAULT_PRODUCTS",
    "DEFAULT_SEED",
    "DIRT_TARGETS",
    "MAX_PRODUCTS",
    "MIN_PRODUCTS",
    "ContradictionKind",
    "DirtKind",
    "DirtLabel",
    "SeedCatalog",
    "SeedProduct",
    "build_manifest",
    "check_kinds",
    "generate_catalog",
    "write_manifest",
]
