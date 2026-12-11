"""Seed (T02) x normalization (T04) x policies (T06, T16): no false positive on faithful text.

The whole seed catalog (every variant), of both profiles (``alimentos``: café,
mel and chocolate, the default since T18; ``multicategoria``: the T02
catalog), is normalized, and the
``FakeGenerator`` writes a draft for each product and channel from the product's
own attributes only, so every draft is faithful (RN-02). The standard
``PolicySet`` of the channel must not flag any blocked term (RN-04, including the
T16 safety claims) nor promotion in ``infantil_nbcal`` (R02-S2, error since T16).

Known limits of the ``FakeGenerator``, left out on purpose (they are about the
fake, not about the policies):

- it ignores the channel limits: one bullet per attribute (above ``bullets_max``)
  and the product name as title (above the ``email`` ``title_max``), so the
  ``lengths`` findings are dropped;
- it cuts the meta description at 150 characters, which can leave half a number
  ("250 ml" -> "2") that ``numbers_in_source`` rightly flags. The check runs on the
  draft with the uncut text as meta description instead.

Findings that remain and are expected: the ``nbcal_notice`` reminder of every
``infantil_nbcal`` draft (R02-A28) and the all-caps title warning on the product
names the seed writes in capitals on purpose (marketplace, R01-A14).
"""

from __future__ import annotations

from collections import Counter

import pytest

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ContentDraft,
    ValidationFinding,
)
from erp_product_content_ai.domain.content.policies import PolicySet
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.devtools.seed import generate_catalog, raw_variants
from tests.fakes import FakeGenerator

FAKE_LIMITS = frozenset({"lengths"})
EXPECTED = {
    ("nbcal_notice", "warning"),  # every infantil_nbcal draft (R02-A28)
    ("title_format", "warning"),  # seed names planted in capitals (R01-A14)
}


def _normalized(profile: str) -> list[Product]:
    catalog = load_catalog_rules()
    seed = generate_catalog(catalog, profile=profile)
    return [normalize(raw, catalog) for p in seed.products for raw in raw_variants(p)]


@pytest.fixture(scope="module")
def food() -> list[Product]:
    return _normalized("alimentos")


@pytest.fixture(scope="module")
def multi() -> list[Product]:
    return _normalized("multicategoria")


@pytest.fixture(scope="module", params=["alimentos", "multicategoria"])
def products(
    request: pytest.FixtureRequest, food: list[Product], multi: list[Product]
) -> list[Product]:
    return food if request.param == "alimentos" else multi


def _faithful(generator: FakeGenerator, product: Product, channel: Channel) -> ContentDraft:
    draft = generator.generate(product, channel)
    if not draft.meta_description:
        return draft
    return draft.model_copy(update={"meta_description": draft.long_description})


def _findings(
    products: list[Product],
    channels: ChannelRules,
    blocked: BlockedTerms,
    generator: FakeGenerator,
) -> list[tuple[Product, Channel, ValidationFinding]]:
    out = []
    for channel in Channel:
        policies = PolicySet.standard_for(channel, channels, blocked)
        for product in products:
            report = policies.check(product, _faithful(generator, product, channel))
            out += [(product, channel, f) for f in report.findings if f.check not in FAKE_LIMITS]
    return out


def test_the_multi_category_catalog_has_every_sensitive_category(
    multi: list[Product], channels: ChannelRules
) -> None:
    present = Counter(p.category for p in multi)
    assert all(present[c] > 0 for c in channels.review.sensitive_categories), present


def test_rn04_faithful_drafts_of_the_whole_catalog_have_no_blocked_term_nor_promotion(
    products: list[Product], channels: ChannelRules, blocked: BlockedTerms
) -> None:
    found = _findings(products, channels, blocked, FakeGenerator())
    unexpected = [
        (p.sku, c.value, f.check, f.severity.value, f.evidence)
        for p, c, f in found
        if (f.check, f.severity.value) not in EXPECTED
    ]
    assert unexpected == []


def test_rn04_the_check_would_see_a_safety_claim(
    multi: list[Product], channels: ChannelRules, blocked: BlockedTerms
) -> None:
    # Guard against a vacuous test: the same run flags an injected claim.
    sensitive = set(channels.review.sensitive_categories)
    one_per_category = list({p.category: p for p in multi if p.category in sensitive}.values())
    found = _findings(one_per_category, channels, blocked, FakeGenerator("Para uso seguro."))
    flagged = {p.category for p, _, f in found if f.check == "blocked_terms"}
    assert flagged == sensitive


def test_rn04_the_food_check_would_see_a_claim(
    food: list[Product], channels: ChannelRules, blocked: BlockedTerms
) -> None:
    # Same guard for the niche: one product of each type, an injected safety claim.
    one_per_type = list({str(p.attribute("product_type")): p for p in food}.values())
    assert len(one_per_type) == 3
    found = _findings(one_per_type, channels, blocked, FakeGenerator("Para uso seguro."))
    assert {p.sku for p, _, f in found if f.check == "blocked_terms"} == {
        p.sku for p in one_per_type
    }
