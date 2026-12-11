"""Reads config/*.yaml and returns the domain rules (the only user of `yaml`)."""

from erp_product_content_ai.infrastructure.config.knowledge import (
    KnowledgeError,
    KnowledgeReport,
    check_knowledge,
    load_knowledge,
)
from erp_product_content_ai.infrastructure.config.loader import (
    CONFIG_DIR,
    load_blocked_terms,
    load_catalog_rules,
    load_channel_rules,
    read_brand_style,
    read_store_name,
)

__all__ = [
    "CONFIG_DIR",
    "KnowledgeError",
    "KnowledgeReport",
    "check_knowledge",
    "load_blocked_terms",
    "load_catalog_rules",
    "load_channel_rules",
    "load_knowledge",
    "read_brand_style",
    "read_store_name",
]
