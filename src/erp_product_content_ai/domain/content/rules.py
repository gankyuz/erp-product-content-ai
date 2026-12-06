"""Content rules: channel limits, blocked terms and review policy (R01, R02, R03).

Business rules that come from research. They are read from config/channels.yaml
and config/blocked_terms.yaml by ``infrastructure/config``; the format of those
files is the shape of these models.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from erp_product_content_ai.domain.content.findings import FindingSeverity
from erp_product_content_ai.domain.shared import Channel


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


class TitleFormat(BaseModel):
    """Title format rules of a channel (R01, marketplace)."""

    forbidden_chars: str  # each character is forbidden (R01-A11, A12): error
    max_word_repeats: int  # articles, prepositions, conjunctions aside (R01-A11): error
    no_all_caps: bool = False  # whole title in capitals (R01-A14, not verified): warning


class ChannelLimits(BaseModel):
    title_max: int
    short_description_max: int
    long_description_max: int
    bullets_max: int
    bullets_total_max: int | None = None  # characters of all bullets together (R01-A13)
    title_format: TitleFormat | None = None  # None = no format rules for the title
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
    """A term the text must not use (RN-04). Matched as whole words, ignoring
    accents and case (R02-P16); inflections are listed as their own terms."""

    term: str
    reason: str
    source: str  # research finding ids, e.g. "R02-A20 (P6)"
    categories: list[str] | None = None  # None = all categories
    severity: FindingSeverity = FindingSeverity.ERROR  # R02-P16
    # R02-P15: the term is allowed when the product has this attribute (the proof,
    # e.g. a dermatological test certificate). None = never allowed.
    allowed_if_attribute: str | None = None


class BlockedTerms(BaseModel):
    """RN-04 (config/blocked_terms.yaml)."""

    terms: list[BlockedTerm]
