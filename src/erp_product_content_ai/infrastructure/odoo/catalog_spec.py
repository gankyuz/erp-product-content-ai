"""Input types for `catalog_writer`: a product catalog as the Odoo 18 model sees it (R04).

These types belong to `infrastructure/odoo/` because they describe Odoo concepts (template,
attribute line, variant). The seed (`infrastructure/devtools/seed/`) builds them; this
package never imports the seed.
"""

from __future__ import annotations

from itertools import product

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AttributeLine(BaseModel):
    """One `product.template.attribute.line` (R04-A11).

    `creates_variants` maps to `product.attribute.create_variant`: `always` when
    True, `no_variant` when False (R04-A9). Odoo does not let this change once
    the attribute is used, so the same attribute name must always be written
    with the same value.
    """

    model_config = ConfigDict(frozen=True)

    attribute: str = Field(min_length=1)  # product.attribute name, e.g. "Marca"
    values: tuple[str, ...] = Field(min_length=1)  # product.attribute.value names
    creates_variants: bool = False

    @model_validator(mode="after")
    def _distinct_values(self) -> AttributeLine:
        if any(not v.strip() for v in self.values):
            raise ValueError(f"empty value in attribute line {self.attribute!r}")
        if len(set(self.values)) != len(self.values):
            raise ValueError(f"repeated value in attribute line {self.attribute!r}")
        return self


class VariantSpec(BaseModel):
    """One `product.product` and the SKU (`default_code`) it must carry (R04-A6, A7)."""

    model_config = ConfigDict(frozen=True)

    sku: str = Field(min_length=1)
    # Variant-creating attribute name -> value name. Empty when the template has
    # no variant-creating line (a single variant).
    combination: dict[str, str] = Field(default_factory=dict)


class TemplateSpec(BaseModel):
    """One `product.template` with its attribute lines and variants (R04-A4, A8)."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1)
    category: str = Field(min_length=1)  # product.category name (root category)
    list_price: float = Field(ge=0)
    description_sale: str | None = None  # None or "" = no description
    attribute_lines: tuple[AttributeLine, ...] = ()
    variants: tuple[VariantSpec, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _variants_match_lines(self) -> TemplateSpec:
        names = [line.attribute for line in self.attribute_lines]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.name!r}: one attribute line per attribute")

        skus = [v.sku for v in self.variants]
        if len(set(skus)) != len(skus):
            raise ValueError(f"{self.name!r}: repeated SKU among variants")

        # Odoo creates one variant per combination of the variant-creating lines
        # (R04-A8), so the spec must list exactly those combinations.
        variant_lines = [line for line in self.attribute_lines if line.creates_variants]
        expected = {
            frozenset(zip([line.attribute for line in variant_lines], combo, strict=True))
            for combo in product(*(line.values for line in variant_lines))
        }
        given = [frozenset(v.combination.items()) for v in self.variants]
        if len(set(given)) != len(given) or set(given) != expected:
            raise ValueError(
                f"{self.name!r}: variants must be every combination of the "
                f"variant-creating lines {[line.attribute for line in variant_lines]}"
            )
        return self

    @property
    def skus(self) -> list[str]:
        return [v.sku for v in self.variants]
