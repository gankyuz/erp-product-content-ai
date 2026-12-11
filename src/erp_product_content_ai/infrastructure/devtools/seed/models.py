"""Seed output: products ready for the catalog writer, labeled with their planted dirt."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from erp_product_content_ai.infrastructure.odoo import TemplateSpec


class DirtKind(StrEnum):
    """Problems planted on purpose (T02 card), recorded in data/seed_manifest.json."""

    MISSING_DESCRIPTION = "missing_description"
    SUPPLIER_TEXT = "supplier_text"  # description copied from a supplier sheet
    MIXED_UNITS = "mixed_units"  # a measure written in a non-canonical unit
    AMBIGUOUS_UNIT = "ambiguous_unit"  # "1.200 g": separator + exactly 3 digits
    CONTRADICTORY_ATTRIBUTES = "contradictory_attributes"
    NEAR_DUPLICATE = "near_duplicate"
    MISSING_REQUIRED_ATTRIBUTE = "missing_required_attribute"
    # T18 (ADR 0011, A.3): recommended attributes left out on purpose. Not an
    # error in the data: normalization warns about each one, nothing blocks.
    THIN_DATA = "thin_data"


class ContradictionKind(StrEnum):
    """The contradictions normalization (T04) detects, and only those."""

    CONFLICTING_VALUES = "conflicting_values"  # same canonical attribute, two labels, two values
    NET_WEIGHT_ABOVE_WEIGHT = "net_weight_above_weight"
    NET_VOLUME_ABOVE_CAPACITY = "net_volume_above_capacity"


# Share of the catalog that gets each kind of dirt. The first five and the
# near-duplicates come from the T02 card; mixed and ambiguous units have no
# target in the card (ASSUMPTION: project choice).
DIRT_TARGETS: dict[DirtKind, float] = {
    DirtKind.MISSING_DESCRIPTION: 0.15,
    DirtKind.SUPPLIER_TEXT: 0.10,
    DirtKind.MIXED_UNITS: 0.20,
    DirtKind.AMBIGUOUS_UNIT: 0.03,
    DirtKind.CONTRADICTORY_ATTRIBUTES: 0.05,
    DirtKind.NEAR_DUPLICATE: 0.05,
    DirtKind.MISSING_REQUIRED_ATTRIBUTE: 0.05,
    DirtKind.THIN_DATA: 0.35,  # ASSUMPTION: about a third of the catalog is thin
}


class DirtLabel(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: DirtKind
    detail: str
    attribute: str | None = None  # canonical key from config/catalog.yaml
    subtype: ContradictionKind | None = None  # only for contradictory_attributes
    related_sku: str | None = None  # near_duplicate: SKU of the original product
    missing: tuple[str, ...] = ()  # thin_data: recommended attributes left out


class SeedProduct(BaseModel):
    """One catalog product: the Odoo template to write plus what was planted in it.

    `sku` identifies the product. Single-variant products carry it as their only
    variant SKU; products with variants (fashion) carry `<sku>-<color>-<size>`
    on each variant, and the template itself has no SKU in Odoo (R04-A6).
    """

    model_config = ConfigDict(frozen=True)

    sku: str
    category: str  # key in config/catalog.yaml
    template: TemplateSpec
    dirt: tuple[DirtLabel, ...] = ()

    def has(self, kind: DirtKind) -> bool:
        return any(d.kind == kind for d in self.dirt)


class SeedCatalog(BaseModel):
    model_config = ConfigDict(frozen=True)

    seed: int
    profile: str = "alimentos"  # see profiles.py
    faker_version: str
    products: tuple[SeedProduct, ...]

    @property
    def templates(self) -> list[TemplateSpec]:
        return [p.template for p in self.products]
