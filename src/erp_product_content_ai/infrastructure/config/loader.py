"""Loads and validates the YAML files in config/ (repository root) into domain rules."""

from __future__ import annotations

from pathlib import Path

import yaml

from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules

# src/erp_product_content_ai/infrastructure/config/loader.py -> repository root
CONFIG_DIR = Path(__file__).resolve().parents[4] / "config"


def _load(name: str, config_dir: Path) -> object:
    with (config_dir / name).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_channel_rules(config_dir: Path = CONFIG_DIR) -> ChannelRules:
    return ChannelRules.model_validate(_load("channels.yaml", config_dir))


def load_blocked_terms(config_dir: Path = CONFIG_DIR) -> BlockedTerms:
    return BlockedTerms.model_validate(_load("blocked_terms.yaml", config_dir))


def load_catalog_rules(config_dir: Path = CONFIG_DIR) -> CatalogRules:
    return CatalogRules.model_validate(_load("catalog.yaml", config_dir))
