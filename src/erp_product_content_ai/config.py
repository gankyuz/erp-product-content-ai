"""Loads YAML configuration from config/."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from erp_product_content_ai.contracts import Channel

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


class ChannelLimits(BaseModel):
    title_max: int
    short_description_max: int
    long_description_max: int
    meta_title_max: int = 60
    meta_description_min: int = 120
    meta_description_max: int = 160
    bullets_max: int = 6


class ReviewPolicy(BaseModel):
    price_threshold: float
    sensitive_categories: list[str] = Field(default_factory=list)


class ChannelsConfig(BaseModel):
    channels: dict[Channel, ChannelLimits]
    review: ReviewPolicy


class BlockedTerm(BaseModel):
    term: str
    reason: str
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
