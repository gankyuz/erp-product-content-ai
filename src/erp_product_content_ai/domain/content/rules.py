"""Content rules: channel limits, blocked terms and review policy (R01, R02, R03).

Business rules that come from research. They are read from config/channels.yaml
and config/blocked_terms.yaml by ``infrastructure/config``; the format of those
files is the shape of these models.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from erp_product_content_ai.domain.content.draft import Channel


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
    """When content goes to the human queue (RN-05, RN-06)."""

    price_threshold: float
    sensitive_categories: list[str] = Field(default_factory=list)


class ChannelRules(BaseModel):
    """Limits per channel (RN-03) and the review policy (config/channels.yaml)."""

    channels: dict[Channel, ChannelLimits]
    review: ReviewPolicy


class BlockedTerm(BaseModel):
    term: str
    reason: str
    source: str  # research finding ids, e.g. "R02-A20 (P6)"
    categories: list[str] | None = None  # None = all categories


class BlockedTerms(BaseModel):
    """RN-04 (config/blocked_terms.yaml)."""

    terms: list[BlockedTerm]
