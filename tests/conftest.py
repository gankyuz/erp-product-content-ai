from __future__ import annotations

import pytest

from erp_product_content_ai.config import (
    BlockedTermsConfig,
    ChannelsConfig,
    load_blocked_terms,
    load_channels,
)
from erp_product_content_ai.contracts import NormalizedAttribute, NormalizedProduct


@pytest.fixture
def channels() -> ChannelsConfig:
    return load_channels()


@pytest.fixture
def blocked() -> BlockedTermsConfig:
    return load_blocked_terms()


@pytest.fixture
def mug() -> NormalizedProduct:
    return NormalizedProduct(
        source_id=1,
        sku="CAN-001",
        name="Caneca de cerâmica Aurora",
        category="cozinha",
        price=49.9,
        attributes=[
            NormalizedAttribute(key="material", value="cerâmica"),
            NormalizedAttribute(key="capacidade", value=350, unit="ml"),
            NormalizedAttribute(key="cor", value="azul"),
        ],
    )
