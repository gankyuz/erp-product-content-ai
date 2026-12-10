"""Products and drafts that make the domain emit every message it can (ADR 0010).

``every_finding()`` runs the real policies on drafts written to break each of
them; ``every_issue()`` normalizes raw products with each kind of ERP defect.
Used by the domain tests (every code is reachable and has its params) and by
the review page tests (every message is worded in Portuguese).
"""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import DataIssue, Product
from erp_product_content_ai.domain.catalog.normalization import normalize
from erp_product_content_ai.domain.content import ContentDraft, FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies import check_duplicate_meta_descriptions
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.groq.judge import claim_finding
from erp_product_content_ai.infrastructure.groq.response import UnsupportedClaim
from tests.builders.content import a_draft, policies_for
from tests.builders.products import a_product, a_raw_product


def _check(product: Product, draft: ContentDraft) -> list[ValidationFinding]:
    return policies_for(draft.channel).check(product, draft).findings


def every_finding() -> list[ValidationFinding]:
    """At least one finding of each code in ``FINDING_MESSAGE_CODES``."""
    mug = a_product().build()
    site = a_draft().for_product(mug).on_channel(Channel.SITE)
    market = a_draft().for_product(mug).on_channel(Channel.MARKETPLACE)
    found: list[ValidationFinding] = []

    # RN-02 numbers and materials, RN-04 blocked terms (error and warning)
    found += _check(
        mug,
        site.with_extra_text(
            "O texto cita 500 ml. Tampa de vidro. Produto 100% seguro. O melhor do mercado."
        ).build(),
    )
    # RN-02 cited attributes: one the product does not have, one the text does not use
    draft = site.build()
    draft = draft.model_copy(update={"cited_attributes": [*draft.cited_attributes, "age_range"]})
    found += _check(mug, draft)
    blue = a_product().with_attribute("color", "Turquesa").build()
    draft = a_draft().for_product(mug).on_channel(Channel.SITE).build()
    found += _check(blue, draft.model_copy(update={"cited_attributes": ["color"]}))
    # RN-03 lengths and meta tags (site)
    found += _check(mug, site.with_text("title", "Caneca " * 20).build())
    found += _check(mug, site.with_text("meta_title", "").build())
    found += _check(mug, site.with_text("meta_description", "Caneca azul").build())
    found += _check(mug, site.with_text("meta_title", "Caneca grande " * 30).build())
    # RN-03 bullets and title format (marketplace)
    draft = market.with_text("title", "CANECA CANECA CANECA!").build()
    found += _check(mug, draft.model_copy(update={"bullets": ["Caneca de cerâmica " * 12] * 6}))
    # R02-S2 NBCAL: promotion, similarity with the breast and the notice
    baby = a_product().in_category("infantil_nbcal").build()
    draft = (
        a_draft()
        .for_product(baby)
        .on_channel(Channel.SITE)
        .with_extra_text("Compre agora. Bico parecido com o seio.")
        .build()
    )
    found += _check(baby, draft)
    # R03 duplicate meta description (a batch check)
    other = a_product().with_sku("CAN-002").build()
    same = "Caneca de cerâmica Aurora, azul, para o café de todo dia."
    pair = [
        a_draft().for_product(p).on_channel(Channel.SITE).with_text("meta_description", same)
        for p in (mug, other)
    ]
    for findings in check_duplicate_meta_descriptions(d.build() for d in pair).values():
        found += findings
    # RN-02 fidelity judge (a model; its finding is built by the adapter)
    found.append(
        claim_finding(
            UnsupportedClaim(
                field="long_description",
                excerpt="conserva o café quente",
                reason="nenhum atributo fala em isolamento térmico",
            )
        )
    )
    assert all(isinstance(f.severity, FindingSeverity) for f in found)
    return found


def every_issue() -> list[DataIssue]:
    """At least one data issue of each code in ``ISSUE_MESSAGE_CODES``."""
    catalog = load_catalog_rules()
    raws = [
        a_raw_product().in_category("Ferramentas").build(),  # unknown category
        a_raw_product().without("brand").build(),  # required missing (blocking)
        a_raw_product().without("material").build(),  # recommended missing
        a_raw_product().with_attribute("Sabor", "Morango").build(),  # unknown attribute
        a_raw_product().with_attribute("Cor", True).build(),  # not a text value
        a_raw_product().with_attribute("Largura", "2 pol").build(),  # unknown unit
        a_raw_product().with_attributes({"Cor": "Azul", "cor": "Verde"}).build(),  # conflict
        a_raw_product().with_attributes({"Peso líquido": "500 g", "Peso": "300 g"}).build(),
    ]
    return [i for raw in raws for i in normalize(raw, catalog).issues]
