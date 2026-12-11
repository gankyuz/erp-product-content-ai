"""The `erp-content seed` steps, as one service the bootstrap hands to the CLI (T02)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from erp_product_content_ai.domain.catalog import CatalogRules, RawProduct
from erp_product_content_ai.infrastructure.devtools.seed.generator import (
    DEFAULT_SEED,
    generate_catalog,
)
from erp_product_content_ai.infrastructure.devtools.seed.manifest import write_manifest
from erp_product_content_ai.infrastructure.devtools.seed.models import SeedCatalog
from erp_product_content_ai.infrastructure.devtools.seed.profiles import DEFAULT_PROFILE
from erp_product_content_ai.infrastructure.devtools.seed.raw import raw_products
from erp_product_content_ai.infrastructure.odoo import (
    CatalogWriteReport,
    LocalizationReport,
    OdooConnection,
    localize_odoo,
    write_catalog,
)


@dataclass(frozen=True)
class CatalogSeeder:
    catalog_rules: CatalogRules

    def generate(
        self,
        *,
        products: int | None = None,
        seed: int | None = None,
        profile: str = DEFAULT_PROFILE,
    ) -> SeedCatalog:
        """Raises ValueError for an unknown profile or a size outside its range
        (``None`` = the profile's default size)."""
        return generate_catalog(
            self.catalog_rules,
            products=products,
            seed=DEFAULT_SEED if seed is None else seed,
            profile=profile,
        )

    def raw_products(self, catalog: SeedCatalog) -> list[RawProduct]:
        """The catalog as extraction would read it from Odoo (one per variant)."""
        return raw_products(catalog)

    def write_manifest(self, catalog: SeedCatalog, path: Path) -> None:
        write_manifest(catalog, self.catalog_rules, path)

    def write_to_odoo(
        self, conn: OdooConnection, catalog: SeedCatalog, *, allow_remote: bool = False
    ) -> CatalogWriteReport:
        """Idempotent by SKU; refuses non-local hosts unless ``allow_remote``."""
        return write_catalog(conn, catalog.templates, allow_remote=allow_remote)

    def localize_odoo(
        self, conn: OdooConnection, *, allow_remote: bool = False
    ) -> LocalizationReport:
        """pt_BR as the site language and BRL as the currency (T20); idempotent;
        refuses non-local hosts unless ``allow_remote``."""
        return localize_odoo(conn, allow_remote=allow_remote)
