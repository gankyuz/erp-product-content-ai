"""Products as read from the ERP (stage 1) and after normalization (stage 2)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

AttributeValue = str | int | float | bool


class RawProduct(BaseModel):
    """Product as it comes from the ERP, before any cleanup."""

    source_id: int
    sku: str
    name: str
    category: str
    price: float
    active: bool = True
    attributes: dict[str, AttributeValue | None] = Field(default_factory=dict)
    existing_description: str | None = None
    image_urls: list[str] = Field(default_factory=list)


class IssueSeverity(StrEnum):
    BLOCKING = "blocking"  # RN-01: product does not go to generation
    WARNING = "warning"


class DataIssue(BaseModel):
    code: str  # e.g. "missing_attribute", "contradictory_size", "unit_unknown"
    field: str | None = None
    message: str
    severity: IssueSeverity


class NormalizedAttribute(BaseModel):
    key: str  # snake_case, e.g. "material", "largura"
    value: AttributeValue
    unit: str | None = None  # canonical unit: "cm", "kg", "ml", ...

    def as_text(self) -> str:
        return f"{self.value} {self.unit}" if self.unit else str(self.value)


class NormalizedProduct(BaseModel):
    source_id: int
    sku: str
    name: str
    category: str
    price: float
    attributes: list[NormalizedAttribute] = Field(default_factory=list)
    issues: list[DataIssue] = Field(default_factory=list)

    @property
    def ready_for_generation(self) -> bool:
        """RN-01."""
        return not any(i.severity == IssueSeverity.BLOCKING for i in self.issues)

    def attribute(self, key: str) -> NormalizedAttribute | None:
        return next((a for a in self.attributes if a.key == key), None)
