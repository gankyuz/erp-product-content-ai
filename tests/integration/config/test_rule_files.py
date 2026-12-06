"""Configuration must stay traceable to research (T13, CLAUDE.md)."""

from __future__ import annotations

import re
from collections import Counter

from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules
from erp_product_content_ai.domain.content.policies.text import fold
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_catalog_rules

_SOURCE = re.compile(r"^R0\d-A\d+")


def test_every_blocked_term_cites_a_research_finding(blocked: BlockedTerms) -> None:
    missing = [t.term for t in blocked.terms if not _SOURCE.match(t.source)]
    assert missing == []


def test_blocked_terms_are_unique(blocked: BlockedTerms) -> None:
    # The match ignores accents (T06, R02-P16), so a spelling without accents
    # is a duplicate too.
    dupes = [term for term, n in Counter(fold(t.term) for t in blocked.terms).items() if n > 1]
    assert dupes == []


def test_proof_attributes_are_attribute_keys(blocked: BlockedTerms) -> None:
    keys = {t.allowed_if_attribute for t in blocked.terms if t.allowed_if_attribute}
    assert keys and all(re.fullmatch(r"[a-z][a-z_]*", k) for k in keys), keys


def test_only_the_research_warnings_are_warnings(blocked: BlockedTerms) -> None:
    # R02 recommends warning for P12, P14 and P17; every other term stays error.
    proposals = {
        t.source.split("(")[-1].rstrip(")") for t in blocked.terms if t.severity == "warning"
    }
    assert proposals == {"P12", "P14", "P17"}


def test_category_scoped_terms_only_target_sensitive_categories(
    blocked: BlockedTerms, channels: ChannelRules
) -> None:
    sensitive = set(channels.review.sensitive_categories)
    used = {c for t in blocked.terms for c in (t.categories or [])}
    assert used <= sensitive, used - sensitive


def test_marketplace_title_fits_every_researched_marketplace(channels: ChannelRules) -> None:
    # R01-A1: Mercado Livre has no category below 60; Amazon 75, Shopee 120, Magalu ~100.
    assert channels.channels[Channel.MARKETPLACE].title_max <= 60


def test_only_site_has_meta_tags(channels: ChannelRules) -> None:
    with_meta = {ch for ch, lim in channels.channels.items() if lim.meta is not None}
    assert with_meta == {Channel.SITE}


def test_meta_targets_are_below_hard_max(channels: ChannelRules) -> None:
    meta = channels.channels[Channel.SITE].meta
    assert meta is not None
    assert meta.title_target < meta.title_hard_max
    assert meta.description_target < meta.description_hard_max


# --- config/catalog.yaml: contract shared by seed (T02) and normalization (T04)


def test_catalog_loads_and_every_category_attribute_is_declared() -> None:
    catalog = load_catalog_rules()  # the model validator rejects unknown attributes
    assert "brand" in catalog.default_required


def test_catalog_covers_every_category_used_in_rules(
    blocked: BlockedTerms, channels: ChannelRules
) -> None:
    catalog = load_catalog_rules()
    used = set(channels.review.sensitive_categories)
    used |= {c for t in blocked.terms for c in (t.categories or [])}
    assert used <= set(catalog.categories), used - set(catalog.categories)


def test_catalog_maps_erp_labels_to_canonical_keys() -> None:
    catalog = load_catalog_rules()
    assert catalog.key_for_label("marca") == "brand"
    assert catalog.key_for_label(" Código de barras ") == "gtin"
    assert catalog.key_for_label("Atributo desconhecido") is None


def test_catalog_labels_are_unique() -> None:
    catalog = load_catalog_rules()
    labels = [lbl.casefold() for a in catalog.attributes.values() for lbl in a.labels]
    assert len(labels) == len(set(labels))


def test_required_attributes_follow_research(blocked: BlockedTerms) -> None:
    catalog = load_catalog_rules()
    assert catalog.required_for("suplementos") == ["brand", "gtin", "anvisa_registration"]
    assert catalog.required_for("categoria_sem_regra") == ["brand"]


def test_catalog_attribute_labels_ignore_extra_spaces() -> None:
    catalog = load_catalog_rules()
    assert catalog.key_for_label("Faixa   etária") == "age_range"
    assert catalog.key_for_label("PESO LÍQUIDO") == "net_weight"


def test_catalog_maps_category_key_or_erp_label_to_key() -> None:
    catalog = load_catalog_rules()
    assert catalog.category_key("cozinha") == "cozinha"
    assert catalog.category_key("Casa e cozinha") == "cozinha"
    assert catalog.category_key("  casa  E   COZINHA ") == "cozinha"
    assert catalog.category_key("Suplementos alimentares") == "suplementos"
    assert catalog.category_key("Eletrônicos") is None


def test_catalog_recommended_attributes_per_category() -> None:
    catalog = load_catalog_rules()
    assert catalog.recommended_for("moda") == ["material", "composition"]
    assert catalog.recommended_for("perfumaria") == []
    assert catalog.recommended_for("categoria_sem_regra") == []
