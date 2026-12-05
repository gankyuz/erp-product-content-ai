"""Product attributes: raw values from the ERP and canonical attributes."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

AttributeValue = str | int | float | bool


class AttributeKind(StrEnum):
    TEXT = "text"
    LENGTH = "length"
    MASS = "mass"
    VOLUME = "volume"


class Attribute(BaseModel):
    """Canonical attribute: catalog key and, for measures, the canonical unit."""

    key: str  # catalog key, e.g. "material", "width"
    value: AttributeValue
    unit: str | None = None  # canonical unit: "cm", "g", "ml"

    def as_text(self) -> str:
        return f"{self.value} {self.unit}" if self.unit else str(self.value)
