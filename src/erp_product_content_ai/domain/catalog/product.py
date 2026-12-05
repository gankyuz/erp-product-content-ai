"""Products as read from the ERP (stage 1) and after normalization (stage 2)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from erp_product_content_ai.domain.catalog.attribute import Attribute, AttributeValue
from erp_product_content_ai.domain.catalog.issues import DataIssue, IssueSeverity
from erp_product_content_ai.domain.shared import Sku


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


class Product(BaseModel):
    """Normalized product: canonical attributes and the data issues found (RN-01)."""

    model_config = ConfigDict(frozen=True)

    source_id: int
    sku: Sku
    name: str
    category: str  # catalog key, or the cleaned ERP name when the category is unknown
    price: float
    attributes: list[Attribute] = Field(default_factory=list)
    issues: list[DataIssue] = Field(default_factory=list)

    @property
    def ready_for_generation(self) -> bool:
        """RN-01."""
        return not any(i.severity == IssueSeverity.BLOCKING for i in self.issues)

    def attribute(self, key: str) -> Attribute | None:
        return next((a for a in self.attributes if a.key == key), None)
