from __future__ import annotations

import pytest

from erp_product_content_ai.config import (
    BlockedTermsConfig,
    ChannelsConfig,
    load_blocked_terms,
    load_channels,
)


@pytest.fixture
def channels() -> ChannelsConfig:
    return load_channels()


@pytest.fixture
def blocked() -> BlockedTermsConfig:
    return load_blocked_terms()
