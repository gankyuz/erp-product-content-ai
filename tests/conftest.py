from __future__ import annotations

import pytest

from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules


@pytest.fixture
def channels() -> ChannelRules:
    return load_channel_rules()


@pytest.fixture
def blocked() -> BlockedTerms:
    return load_blocked_terms()
