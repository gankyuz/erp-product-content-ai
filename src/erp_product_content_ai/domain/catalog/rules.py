"""Catalog rules: canonical attributes and categories (config/catalog.yaml, R05).

Shared by seed (T02), extraction and normalization. Read by ``infrastructure/config``.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from erp_product_content_ai.domain.catalog.attribute import AttributeKind
from erp_product_content_ai.domain.catalog.category import CategoryKey


class AttributeDef(BaseModel):
    """Canonical attribute (config/catalog.yaml)."""

    labels: list[str]  # names accepted in the ERP, e.g. ["Marca"]
    kind: AttributeKind
    unit: str | None = None  # canonical unit for measures: cm, g, ml

    @model_validator(mode="after")
    def _unit_matches_kind(self) -> AttributeDef:
        if (self.kind == AttributeKind.TEXT) != (self.unit is None):
            raise ValueError("measures need a unit; text attributes must not have one")
        return self


class CategoryDef(BaseModel):
    label: str  # name shown in the ERP
    required: list[str]  # RN-01: blocking when missing
    recommended: list[str] = Field(default_factory=list)  # warning when missing


class CatalogRules(BaseModel):
    """Attributes and categories shared by seed (T02), extraction and normalization."""

    default_required: list[str]
    attributes: dict[str, AttributeDef]
    categories: dict[str, CategoryDef]

    @model_validator(mode="after")
    def _known_attributes(self) -> CatalogRules:
        used = set(self.default_required)
        for cat in self.categories.values():
            used |= set(cat.required) | set(cat.recommended)
        unknown = used - set(self.attributes)
        if unknown:
            raise ValueError(f"unknown attributes in categories: {sorted(unknown)}")
        return self

    def required_for(self, category: str) -> list[str]:
        cat = self.categories.get(category)
        return cat.required if cat else self.default_required

    def recommended_for(self, category: str) -> list[str]:
        cat = self.categories.get(category)
        return cat.recommended if cat else []

    def key_for_label(self, label: str) -> str | None:
        """Canonical key for an ERP attribute name (ignores case and extra spaces)."""
        wanted = _fold(label)
        for key, attr in self.attributes.items():
            if any(_fold(lbl) == wanted for lbl in attr.labels):
                return key
        return None

    def category_key(self, name: str) -> CategoryKey | None:
        """Category key for a key ("cozinha") or ERP label ("Casa e cozinha").

        Ignores case and extra spaces. Returns None for unknown categories.
        """
        wanted = _fold(name)
        for key, cat in self.categories.items():
            if wanted in (_fold(key), _fold(cat.label)):
                return CategoryKey(key)
        return None


def _fold(text: str) -> str:
    """Case- and whitespace-insensitive form used to compare ERP names."""
    return " ".join(text.split()).casefold()
