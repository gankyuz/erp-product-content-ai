"""Project configuration: typed models and loaders for config/*.yaml."""

from erp_product_content_ai.config.loader import (
    CONFIG_DIR,
    load_blocked_terms,
    load_catalog,
    load_channels,
)
from erp_product_content_ai.config.models import (
    AttributeDef,
    AttributeKind,
    BlockedTerm,
    BlockedTermsConfig,
    CatalogConfig,
    CategoryDef,
    ChannelLimits,
    ChannelsConfig,
    MetaPolicy,
    ReviewPolicy,
)

__all__ = [
    "CONFIG_DIR",
    "AttributeDef",
    "AttributeKind",
    "BlockedTerm",
    "BlockedTermsConfig",
    "CatalogConfig",
    "CategoryDef",
    "ChannelLimits",
    "ChannelsConfig",
    "MetaPolicy",
    "ReviewPolicy",
    "load_blocked_terms",
    "load_catalog",
    "load_channels",
]
