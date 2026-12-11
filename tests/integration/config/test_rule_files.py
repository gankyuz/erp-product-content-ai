"""Configuration must stay traceable to research (T13, CLAUDE.md)."""

from __future__ import annotations

import re
from collections import Counter

from erp_product_content_ai.domain.catalog import same_value
from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules
from erp_product_content_ai.domain.content.policies.text import fold
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_catalog_rules

_SOURCE = re.compile(r"^R0\d-A\d+")
_R09_WARNINGS = {  # R09 table (b): the terms it proposes as warning, nothing else
    "polifenóis",
    "flavonoides",
    "saudável",
    "bem-estar",
    "relaxante",
    "acalma",
    "contém glúten",
    "puro",
    "pura",
    "café gourmet",
    "gourmet",
    "café superior",
    "café tradicional",
    "extraforte",
    "café especial",
    "cafés especiais",
    "artesanal",
    "artesanais",
    "feito à mão",
    "caseiro",
    "caseira",
    "feito em casa",
    "produto natural",
    "mel natural",
    "puro e natural",
    "natural e puro",
    "para crianças",
    "para as crianças",
    "criançada",
    "kids",
    "lancheira",
    "infantil",
}


def test_every_blocked_term_cites_a_research_finding(blocked: BlockedTerms) -> None:
    missing = [t.term for t in blocked.terms if not _SOURCE.match(t.source)]
    assert missing == []


def test_blocked_terms_are_unique(blocked: BlockedTerms) -> None:
    # The match ignores accents (T06, R02-P16), so a spelling without accents
    # is a duplicate too. The same term may be two rules in different categories
    # ("orgânico": cosmetics R02-P8, food R09-A31), never twice in one.
    pairs = Counter((fold(t.term), c) for t in blocked.terms for c in (t.categories or ["*"]))
    assert [pair for pair, n in pairs.items() if n > 1] == []


def test_proof_attributes_are_catalog_attributes(blocked: BlockedTerms) -> None:
    catalog = load_catalog_rules()
    keys = {p.attribute for t in blocked.terms for p in t.proofs}
    assert keys and all(re.fullmatch(r"[a-z][a-z_0-9]*", k) for k in keys), keys
    # Before T18 the proofs of R02 had no attribute in the catalog (ASSUMPTION in
    # the YAML); every proof R09 brought is a catalog attribute.
    r09 = {p.attribute for t in blocked.terms if t.source.startswith("R09") for p in t.proofs}
    assert r09 and r09 <= set(catalog.attributes), r09 - set(catalog.attributes)


def test_proof_values_belong_to_the_attribute_vocabulary(blocked: BlockedTerms) -> None:
    catalog = load_catalog_rules()
    for term in blocked.terms:
        for proof in term.proofs:
            vocabulary = catalog.attributes[proof.attribute].values if proof.equals else None
            if proof.equals is not None:
                assert vocabulary is not None, (term.term, proof.attribute)
                assert any(same_value(v, proof.equals) for v in vocabulary), term.term


def test_only_the_research_warnings_are_warnings(blocked: BlockedTerms) -> None:
    # R02 recommends warning for P12, P14 and P17; R09 for the terms of its table
    # (b) listed above; every other term stays error.
    warnings = [t for t in blocked.terms if t.severity == "warning"]
    r02 = {t.source.split("(")[-1].rstrip(")") for t in warnings if t.source.startswith("R02")}
    assert r02 == {"P12", "P14", "P17"}
    assert {t.term for t in warnings if t.source.startswith("R09")} == _R09_WARNINGS


def test_category_scoped_terms_only_target_sensitive_categories_or_food(
    blocked: BlockedTerms, channels: ChannelRules
) -> None:
    # `alimentos` left the mandatory review (ADR 0012) but keeps its claims (R09).
    sensitive = set(channels.review.sensitive_categories) | {"alimentos"}
    used = {c for t in blocked.terms for c in (t.categories or [])}
    assert used <= sensitive, used - sensitive


def test_food_left_the_mandatory_review_and_other_food_stays(channels: ChannelRules) -> None:
    # ADR 0012, update of 2026-12-11; R09 (c).
    assert "alimentos" not in channels.review.sensitive_categories
    assert "alimentos_outros" in channels.review.sensitive_categories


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
