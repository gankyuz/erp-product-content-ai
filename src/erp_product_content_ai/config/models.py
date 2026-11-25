"""Typed models for the YAML files in config/ (repository root)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from erp_product_content_ai.domain import Channel


class MetaPolicy(BaseModel):
    """Meta tags for web pages (R03).

    Google has no character limit for <title> or meta description (R03-A1, A8),
    so lengths are generation *targets*, not validation errors. Only empty,
    degenerate or technically broken values are errors.
    """

    title_target: int  # used by the generator prompt (T05)
    description_target: int
    title_hard_max: int  # ASSUMPTION: guard against broken LLM output only
    description_hard_max: int
    description_min_words: int  # ASSUMPTION: catches degenerate text (R03-A27)


class ChannelLimits(BaseModel):
    title_max: int
    short_description_max: int
    long_description_max: int
    bullets_max: int
    meta: MetaPolicy | None = None  # None = channel has no meta tags


class ReviewPolicy(BaseModel):
    price_threshold: float
    sensitive_categories: list[str] = Field(default_factory=list)


class ChannelsConfig(BaseModel):
    channels: dict[Channel, ChannelLimits]
    review: ReviewPolicy


class BlockedTerm(BaseModel):
    term: str
    reason: str
    source: str  # research finding ids, e.g. "R02-A20 (P6)"
    categories: list[str] | None = None  # None = all categories


class BlockedTermsConfig(BaseModel):
    terms: list[BlockedTerm]


class AttributeKind(StrEnum):
    TEXT = "text"
    LENGTH = "length"
    MASS = "mass"
    VOLUME = "volume"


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


class CatalogConfig(BaseModel):
    """Attributes and categories shared by seed (T02), extraction and normalization."""

    default_required: list[str]
    attributes: dict[str, AttributeDef]
    categories: dict[str, CategoryDef]

    @model_validator(mode="after")
    def _known_attributes(self) -> CatalogConfig:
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

    def category_key(self, name: str) -> str | None:
        """Category key for a key ("cozinha") or ERP label ("Casa e cozinha").

        Ignores case and extra spaces. Returns None for unknown categories.
        """
        wanted = _fold(name)
        for key, cat in self.categories.items():
            if wanted in (_fold(key), _fold(cat.label)):
                return key
        return None


def _fold(text: str) -> str:
    """Case- and whitespace-insensitive form used to compare ERP names."""
    return " ".join(text.split()).casefold()
