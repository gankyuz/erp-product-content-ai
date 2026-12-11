"""Catalog rules: canonical attributes and categories (config/catalog.yaml, R05, R08, R09).

Shared by seed (T02), extraction and normalization. Read by ``infrastructure/config``.

Since T18 (ADR 0011, 0012) a category may list **product types** (``product_type``
attribute, e.g. ``alimentos`` -> café, mel, chocolate), each with its own
recommended attributes, and a text attribute may carry a controlled
**vocabulary** (``values``). Neither is required: a product without a type is
checked against its category only.
"""

from __future__ import annotations

import re
import unicodedata

from pydantic import BaseModel, Field, model_validator

from erp_product_content_ai.domain.catalog.attribute import AttributeKind
from erp_product_content_ai.domain.catalog.category import CategoryKey

PRODUCT_TYPE = "product_type"  # the attribute that links a product to its type (ADR 0011)


class AttributeDef(BaseModel):
    """Canonical attribute (config/catalog.yaml)."""

    labels: list[str]  # names accepted in the ERP, e.g. ["Marca"]
    kind: AttributeKind
    unit: str | None = None  # canonical unit for measures: cm, g, ml
    # Controlled vocabulary of a text attribute (R09); None = free text. Guides the
    # seed and the people who fill the ERP; values are compared with ``same_value``.
    values: list[str] | None = None
    # Several values in one ERP field, separated by commas ("Caramelo, chocolate").
    multiple: bool = False

    @model_validator(mode="after")
    def _unit_matches_kind(self) -> AttributeDef:
        if (self.kind == AttributeKind.TEXT) != (self.unit is None):
            raise ValueError("measures need a unit; text attributes must not have one")
        if self.values is not None and (self.kind != AttributeKind.TEXT or not self.values):
            raise ValueError("a vocabulary (values) needs a text attribute and at least one value")
        return self


class ProductTypeDef(BaseModel):
    """A product type of a category (ADR 0011, A.1): ``mel``, ``café``..."""

    label: str  # value written in the ERP attribute "Tipo de produto"
    recommended: list[str] = Field(default_factory=list)  # on top of the category's


class CategoryDef(BaseModel):
    label: str  # name shown in the ERP
    required: list[str]  # RN-01: blocking when missing
    recommended: list[str] = Field(default_factory=list)  # warning when missing
    product_types: dict[str, ProductTypeDef] = Field(default_factory=dict)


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
            for kind in cat.product_types.values():
                used |= set(kind.recommended)
            if cat.product_types:
                used.add(PRODUCT_TYPE)
        unknown = used - set(self.attributes)
        if unknown:
            raise ValueError(f"unknown attributes in categories: {sorted(unknown)}")
        return self

    def required_for(self, category: str) -> list[str]:
        cat = self.categories.get(category)
        return cat.required if cat else self.default_required

    def recommended_for(self, category: str, product_type: str | None = None) -> list[str]:
        """The category's recommended attributes, then the type's (no repeats)."""
        cat = self.categories.get(category)
        if cat is None:
            return []
        kind = cat.product_types.get(product_type) if product_type else None
        extra = kind.recommended if kind else []
        return _unique([*cat.recommended, *extra])

    def expected_for(self, category: str, product_type: str | None = None) -> list[str]:
        """Required and recommended attributes of the category and type (completeness)."""
        return _unique(
            [*self.required_for(category), *self.recommended_for(category, product_type)]
        )

    def product_type_key(self, category: str, value: str) -> str | None:
        """Type key for an ERP value ("Café" or "cafe") in ``category``; None if unknown."""
        cat = self.categories.get(category)
        if cat is None:
            return None
        wanted = _slug(value)
        for key, kind in cat.product_types.items():
            if wanted in (_slug(key), _slug(kind.label)):
                return key
        return None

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


def same_value(value: str, expected: str) -> bool:
    """``value`` is ``expected``, ignoring case, accents, spaces and punctuation:
    ``"Não contém glúten"`` is ``"nao_contem_gluten"``. A value with several items
    ("Leite, soja") matches when one of its items does."""
    wanted = _slug(expected)
    return _slug(value) == wanted or any(_slug(part) == wanted for part in value.split(","))


def _slug(text: str) -> str:
    return re.sub(r"[^0-9a-z]+", "_", _strip_accents(text).casefold()).strip("_")


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _unique(keys: list[str]) -> list[str]:
    return list(dict.fromkeys(keys))


def _fold(text: str) -> str:
    """Case- and whitespace-insensitive form used to compare ERP names."""
    return " ".join(text.split()).casefold()
