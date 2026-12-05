"""Fluent builders for test data (ADR 0009, section 7.6).

Each builder starts from valid defaults, so a test only states what matters to
it. Builders are immutable: every call returns a new builder, and ``build()``
fails early, saying what is wrong.

    product = a_raw_product().in_category("Suplementos alimentares").without("gtin").build()
"""

from tests.builders.content import (
    ContentItemBuilder,
    DraftBuilder,
    a_content_item,
    a_draft,
    policies_for,
    review_policy,
)
from tests.builders.products import (
    ProductBuilder,
    RawProductBuilder,
    a_product,
    a_raw_product,
)

__all__ = [
    "ContentItemBuilder",
    "a_content_item",
    "policies_for",
    "review_policy",
    "DraftBuilder",
    "ProductBuilder",
    "RawProductBuilder",
    "a_draft",
    "a_product",
    "a_raw_product",
]
