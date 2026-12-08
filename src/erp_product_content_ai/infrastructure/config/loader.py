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


def read_brand_style(config_dir: Path = CONFIG_DIR) -> str:
    """The brand style guide (config/brand_style.yaml) as text for the generator prompt.

    Read as text, without comment lines, not parsed: the guide is prompt material,
    not a domain rule. ASSUMPTION: the file is not valid YAML today (line 24, an
    unquoted ": " inside a list item), so parsing it would fail; as text the model
    reads it the same way. ``approved_examples_dir`` is a project path, not style,
    and is left out.
    """
    text = (config_dir / "brand_style.yaml").read_text(encoding="utf-8")
    lines = [
        line
        for line in text.splitlines()
        if not line.lstrip().startswith(("#", "approved_examples_dir:"))
    ]
    return "\n".join(lines).strip()


def read_store_name(config_dir: Path = CONFIG_DIR) -> str:
    """The store name (``brand`` in config/brand_style.yaml), which the guide puts
    at the end of the ``meta_title`` (R03-A10). Told to the fidelity judge, so it
    does not take the store for a claim about the product (T16)."""
    style = _load("brand_style.yaml", config_dir)
    brand = style.get("brand") if isinstance(style, dict) else None
    if not isinstance(brand, str) or not brand.strip():
        raise ValueError(f"{config_dir / 'brand_style.yaml'}: 'brand' (the store name) is missing")
    return brand.strip()
