"""Configuration must stay traceable to research (T13, CLAUDE.md)."""

from __future__ import annotations

import re
from collections import Counter

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.contracts import Channel

_SOURCE = re.compile(r"^R0\d-A\d+")


def test_every_blocked_term_cites_a_research_finding(blocked: BlockedTermsConfig) -> None:
    missing = [t.term for t in blocked.terms if not _SOURCE.match(t.source)]
    assert missing == []


def test_blocked_terms_are_unique(blocked: BlockedTermsConfig) -> None:
    dupes = [term for term, n in Counter(t.term.lower() for t in blocked.terms).items() if n > 1]
    assert dupes == []


def test_category_scoped_terms_only_target_sensitive_categories(
    blocked: BlockedTermsConfig, channels: ChannelsConfig
) -> None:
    sensitive = set(channels.review.sensitive_categories)
    used = {c for t in blocked.terms for c in (t.categories or [])}
    assert used <= sensitive, used - sensitive


def test_marketplace_title_fits_every_researched_marketplace(channels: ChannelsConfig) -> None:
    # R01-A1: Mercado Livre has no category below 60; Amazon 75, Shopee 120, Magalu ~100.
    assert channels.channels[Channel.MARKETPLACE].title_max <= 60


def test_only_site_has_meta_tags(channels: ChannelsConfig) -> None:
    with_meta = {ch for ch, lim in channels.channels.items() if lim.meta is not None}
    assert with_meta == {Channel.SITE}


def test_meta_targets_are_below_hard_max(channels: ChannelsConfig) -> None:
    meta = channels.channels[Channel.SITE].meta
    assert meta is not None
    assert meta.title_target < meta.title_hard_max
    assert meta.description_target < meta.description_hard_max
