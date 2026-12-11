"""Synthetic catalog for the development Odoo (T02, ADR 0007).

Generates products from config/catalog.yaml with Faker (optional `seed` extra),
plants labeled problems on purpose and writes the manifest. Writing to Odoo
goes through `infrastructure.odoo.write_catalog`, never directly. `CatalogSeeder` is
what the bootstrap hands to the `erp-content seed` command.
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
from erp_product_content_ai.infrastructure.devtools.seed.profiles import (
    DEFAULT_PROFILE,
    PROFILES,
    Profile,
)
from erp_product_content_ai.infrastructure.devtools.seed.raw import raw_products, raw_variants
from erp_product_content_ai.infrastructure.devtools.seed.seeder import CatalogSeeder

__all__ = [
    "CatalogSeeder",
    "DEFAULT_PRODUCTS",
    "DEFAULT_PROFILE",
    "DEFAULT_SEED",
    "DIRT_TARGETS",
    "MAX_PRODUCTS",
    "MIN_PRODUCTS",
    "PROFILES",
    "ContradictionKind",
    "DirtKind",
    "DirtLabel",
    "Profile",
    "SeedCatalog",
    "SeedProduct",
    "build_manifest",
    "check_kinds",
    "generate_catalog",
    "raw_products",
    "raw_variants",
    "write_manifest",
]
