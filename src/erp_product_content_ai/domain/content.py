"""Generated channel content (stage 3)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Channel(StrEnum):
    SITE = "site"
    MARKETPLACE = "marketplace"
    EMAIL = "email"


class GeneratedContent(BaseModel):
    sku: str
    channel: Channel
    title: str
    short_description: str
    long_description: str
    bullets: list[str] = Field(default_factory=list)
    meta_title: str
    meta_description: str
    keywords: list[str] = Field(default_factory=list)
    cited_attributes: list[str] = Field(
        default_factory=list,
        description="Attribute keys the model claims to have used. Checked by RN-02.",
    )
    model: str
    prompt_version: str
    generated_at: datetime
    input_tokens: int = 0
    output_tokens: int = 0

    def all_text(self) -> str:
        parts = [
            self.title,
            self.short_description,
            self.long_description,
            *self.bullets,
            self.meta_title,
            self.meta_description,
        ]
        return "\n".join(parts)
