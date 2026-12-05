"""ADR 0004: generated content goes only to e-commerce fields, never to description_sale."""

from __future__ import annotations

from erp_product_content_ai.domain.publishing import ECOMMERCE_FIELDS, NEVER_WRITTEN
from erp_product_content_ai.domain.publishing.fields import source_fields


def test_rn07_description_sale_is_never_a_target() -> None:
    assert "description_sale" in NEVER_WRITTEN
    assert set(ECOMMERCE_FIELDS).isdisjoint(NEVER_WRITTEN)


def test_rn07_targets_are_the_adr_0004_fields() -> None:
    assert set(ECOMMERCE_FIELDS) == {
        "description_ecommerce",
        "website_description",
        "website_meta_title",
        "website_meta_description",
    }


def test_every_target_is_built_from_existing_draft_fields() -> None:
    assert source_fields() == {
        "short_description",
        "bullets",
        "long_description",
        "meta_title",
        "meta_description",
    }
