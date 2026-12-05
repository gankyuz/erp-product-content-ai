"""Builders for products: as the ERP delivers them and after normalization."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import cache
from typing import Self

from erp_product_content_ai.domain import (
    AttributeValue,
    DataIssue,
    IssueSeverity,
    NormalizedAttribute,
    NormalizedProduct,
    RawProduct,
)
from erp_product_content_ai.domain.catalog import AttributeKind, CatalogRules
from erp_product_content_ai.infrastructure.config import load_catalog_rules

# Synthetic sample values for the text attributes of config/catalog.yaml.
# Measures get "10 <canonical unit>". Not real brands nor real registrations.
_SAMPLES: dict[str, str] = {
    "brand": "Aurora",
    "model": "Clássica",
    "material": "Cerâmica",
    "color": "Azul",
    "size": "M",
    "gender": "Feminino",
    "composition": "Algodão",
    "care_instructions": "Lavar à mão",
    "age_range": "A partir de 3 anos",
    "shelf_life": "12 meses",
    "gtin": "7891234567895",
    "anvisa_registration": "Registro sintético",
    "anvisa_notification": "Notificação sintética",
    "inmetro_registration": "Selo sintético",
}


@cache
def _catalog() -> CatalogRules:
    return load_catalog_rules()


def _default_attributes(category: str) -> dict[str, AttributeValue | None]:
    """Required and recommended attributes of the category, under their first ERP label."""
    catalog = _catalog()
    key = catalog.category_key(category)
    keys = (
        [*catalog.required_for(key), *catalog.recommended_for(key)]
        if key is not None
        else list(catalog.default_required)
    )
    out: dict[str, AttributeValue | None] = {}
    for attr_key in keys:
        definition = catalog.attributes[attr_key]
        value = (
            _SAMPLES.get(attr_key, "Exemplo")
            if definition.kind == AttributeKind.TEXT
            else f"10 {definition.unit}"
        )
        out[definition.labels[0]] = value
    return out


def _canonical_key(label: str) -> str | None:
    return _catalog().key_for_label(label)


@dataclass(frozen=True)
class RawProductBuilder:
    """A ``RawProduct`` as extraction delivers it: ERP category and attribute names.

    By default the product has every required and recommended attribute of its
    category, so it normalizes without blocking issues.
    """

    source_id: int = 1
    sku: str = "CAN-001"
    name: str = "Caneca de cerâmica Aurora"
    category: str = "Casa e cozinha"
    price: float = 49.9
    active: bool = True
    existing_description: str | None = None
    defaults: bool = True
    added: tuple[tuple[str, AttributeValue | None], ...] = ()
    removed: tuple[str, ...] = ()

    def in_category(self, category: str) -> Self:
        return replace(self, category=category)

    def with_sku(self, sku: str) -> Self:
        return replace(self, sku=sku)

    def named(self, name: str) -> Self:
        return replace(self, name=name)

    def priced_at(self, price: float) -> Self:
        return replace(self, price=price)

    def with_source_id(self, source_id: int) -> Self:
        return replace(self, source_id=source_id)

    def inactive(self) -> Self:
        return replace(self, active=False)

    def with_description(self, text: str | None) -> Self:
        return replace(self, existing_description=text)

    def with_attribute(self, label: str, value: AttributeValue | None) -> Self:
        """Set an attribute under its ERP name (``"Marca"``, ``"Peso líquido"``)."""
        if not label:
            raise ValueError("with_attribute() needs an ERP attribute name")
        return replace(self, added=(*self.added, (label, value)))

    def with_attributes(self, attributes: Mapping[str, AttributeValue | None]) -> Self:
        builder = self
        for label, value in attributes.items():
            builder = builder.with_attribute(label, value)
        return builder

    def without(self, name: str) -> Self:
        """Drop an attribute by ERP name (``"GTIN"``) or catalog key (``"gtin"``)."""
        return replace(self, removed=(*self.removed, name))

    def without_attributes(self) -> Self:
        """Start from no attributes at all (the category defaults are dropped too)."""
        return replace(self, defaults=False, added=(), removed=())

    def build(self) -> RawProduct:
        if not self.sku.strip():
            raise ValueError("a raw product needs a SKU: call with_sku()")
        if not self.category.strip():
            raise ValueError("a raw product needs a category: call in_category()")
        attributes = _default_attributes(self.category) if self.defaults else {}
        for label, value in self.added:
            attributes[label] = value
        for name in self.removed:
            matches = [lbl for lbl in attributes if name in (lbl, _canonical_key(lbl))]
            if not matches:
                raise ValueError(
                    f"without({name!r}): the product has no attribute with that ERP name "
                    f"or catalog key; it has {sorted(attributes)}"
                )
            for label in matches:
                del attributes[label]
        return RawProduct(
            source_id=self.source_id,
            sku=self.sku,
            name=self.name,
            category=self.category,
            price=self.price,
            active=self.active,
            attributes=attributes,
            existing_description=self.existing_description,
        )


def a_raw_product() -> RawProductBuilder:
    return RawProductBuilder()


_MUG_ATTRIBUTES = (
    NormalizedAttribute(key="material", value="cerâmica"),
    NormalizedAttribute(key="capacidade", value=350, unit="ml"),
    NormalizedAttribute(key="cor", value="azul"),
)


@dataclass(frozen=True)
class ProductBuilder:
    """A normalized product. Defaults: a clean, cheap kitchen mug ready for generation."""

    source_id: int = 1
    sku: str = "CAN-001"
    name: str = "Caneca de cerâmica Aurora"
    category: str = "cozinha"
    price: float = 49.9
    attributes: tuple[NormalizedAttribute, ...] = _MUG_ATTRIBUTES
    issues: tuple[DataIssue, ...] = ()

    def in_category(self, category: str) -> Self:
        return replace(self, category=category)

    def with_sku(self, sku: str) -> Self:
        return replace(self, sku=sku)

    def named(self, name: str) -> Self:
        return replace(self, name=name)

    def priced_at(self, price: float) -> Self:
        return replace(self, price=price)

    def with_attribute(self, key: str, value: AttributeValue, unit: str | None = None) -> Self:
        """Add or replace a normalized attribute (catalog key, canonical unit)."""
        kept = tuple(a for a in self.attributes if a.key != key)
        return replace(
            self, attributes=(*kept, NormalizedAttribute(key=key, value=value, unit=unit))
        )

    def without(self, key: str) -> Self:
        if all(a.key != key for a in self.attributes):
            raise ValueError(
                f"without({key!r}): the product has no such attribute; "
                f"it has {[a.key for a in self.attributes]}"
            )
        return replace(self, attributes=tuple(a for a in self.attributes if a.key != key))

    def without_attributes(self) -> Self:
        return replace(self, attributes=())

    def with_issue(
        self,
        code: str,
        *,
        field: str | None = None,
        severity: IssueSeverity = IssueSeverity.WARNING,
        message: str = "test issue",
    ) -> Self:
        issue = DataIssue(code=code, field=field, message=message, severity=severity)
        return replace(self, issues=(*self.issues, issue))

    def with_blocking_issue(self, code: str, *, field: str | None = None) -> Self:
        return self.with_issue(code, field=field, severity=IssueSeverity.BLOCKING)

    def build(self) -> NormalizedProduct:
        if not self.sku.strip():
            raise ValueError("a product needs a SKU: call with_sku()")
        if not self.name.strip():
            raise ValueError("a product needs a name: call named()")
        return NormalizedProduct(
            source_id=self.source_id,
            sku=self.sku,
            name=self.name,
            category=self.category,
            price=self.price,
            attributes=[a.model_copy() for a in self.attributes],
            issues=[i.model_copy() for i in self.issues],
        )


def a_product() -> ProductBuilder:
    return ProductBuilder()
