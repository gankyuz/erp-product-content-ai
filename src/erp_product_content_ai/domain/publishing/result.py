"""Result of writing content back to the ERP (stage 7)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from erp_product_content_ai.domain.shared import Channel, Sku


class PublishResult(BaseModel):
    sku: Sku
    channel: Channel
    dry_run: bool
    success: bool
    before: dict[str, str | None] = Field(default_factory=dict)
    after: dict[str, str | None] = Field(default_factory=dict)
    error: str | None = None
