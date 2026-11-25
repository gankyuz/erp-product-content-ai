"""Loads and validates the YAML files in config/ (repository root)."""

from __future__ import annotations

from pathlib import Path

import yaml

from erp_product_content_ai.config.models import (
    BlockedTermsConfig,
    CatalogConfig,
    ChannelsConfig,
)

# src/erp_product_content_ai/config/loader.py -> repository root
CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


def _load(name: str, config_dir: Path) -> object:
    with (config_dir / name).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_channels(config_dir: Path = CONFIG_DIR) -> ChannelsConfig:
    return ChannelsConfig.model_validate(_load("channels.yaml", config_dir))


def load_blocked_terms(config_dir: Path = CONFIG_DIR) -> BlockedTermsConfig:
    return BlockedTermsConfig.model_validate(_load("blocked_terms.yaml", config_dir))


def load_catalog(config_dir: Path = CONFIG_DIR) -> CatalogConfig:
    return CatalogConfig.model_validate(_load("catalog.yaml", config_dir))
