"""Loads YAML configuration from config/."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from erp_product_content_ai.contracts import Channel

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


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


def _load(name: str, config_dir: Path) -> object:
    with (config_dir / name).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_channels(config_dir: Path = CONFIG_DIR) -> ChannelsConfig:
    return ChannelsConfig.model_validate(_load("channels.yaml", config_dir))


def load_blocked_terms(config_dir: Path = CONFIG_DIR) -> BlockedTermsConfig:
    return BlockedTermsConfig.model_validate(_load("blocked_terms.yaml", config_dir))
