"""R02-S2: infantil_nbcal — no promotion (error since T16), no similarity with
breastfeeding, and the Ministry of Health notice left to the reviewer (the catalog
has no product type)."""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import FindingSeverity
from erp_product_content_ai.domain.content.policies import check_nbcal
from erp_product_content_ai.domain.content.policies.nbcal import (
    NOTICE_FORMULA_AND_MILK,
    NOTICE_TRANSITION_FOOD,
)
from tests.builders import a_draft, a_product


def _bottle() -> Product:
    return (
        a_product()
        .named("Mamadeira Aurora 240 ml")
        .in_category("infantil_nbcal")
        .without_attributes()
        .with_attribute("material", "polipropileno")
        .with_attribute("capacity", 240, "ml")
        .build()
    )


# T16 (human decision of 2026-12-06): promotion is an error, so it is repaired
# (RN-09) and blocks approval; the other two stay warnings for the reviewer.
SEVERITY = {
    "nbcal_promotion": FindingSeverity.ERROR,
    "nbcal_similarity": FindingSeverity.WARNING,
    "nbcal_notice": FindingSeverity.WARNING,
}


def _checks(product: Product, text: str) -> dict[str, str | None]:
    draft = a_draft().for_product(product).with_extra_text(text).build()
    findings = check_nbcal(product, draft)
    assert all(f.severity == SEVERITY[f.check] for f in findings)
    return {f.check: f.evidence for f in findings}


def test_rn04_nbcal_similarity_with_the_breast_is_flagged() -> None:
    found = _checks(_bottle(), "Bico parecido com o SEIO materno.")
    assert found["nbcal_similarity"] == "SEIO"


def test_rn04_nbcal_promotional_text_is_flagged() -> None:
    found = _checks(_bottle(), "Aproveite: ideal para o seu bebê.")
    assert found["nbcal_promotion"] == "Aproveite"


def test_rn04_nbcal_promotional_text_is_an_error() -> None:
    draft = a_draft().for_product(_bottle()).with_extra_text("Ideal para uso diário.").build()
    [promotion] = [f for f in check_nbcal(_bottle(), draft) if f.check == "nbcal_promotion"]
    assert promotion.severity == FindingSeverity.ERROR
    assert promotion.evidence == "Ideal para"


def test_rn04_nbcal_technical_text_only_gets_the_notice_reminder() -> None:
    found = _checks(_bottle(), "Mamadeira de polipropileno com 240 ml.")
    assert found == {"nbcal_notice": None}


def test_rn04_nbcal_notice_in_the_text_is_quoted_for_the_reviewer() -> None:
    # The sentence says "aleitamento materno" and "amamentando": not a similarity claim.
    for notice in (NOTICE_FORMULA_AND_MILK, NOTICE_TRANSITION_FOOD):
        found = _checks(_bottle(), notice + ".")
        assert found == {"nbcal_notice": notice}


def test_rn04_nbcal_rules_apply_only_to_the_category() -> None:
    mug = a_product().build()
    draft = a_draft().for_product(mug).with_extra_text("Aproveite, peito de frango.").build()
    assert check_nbcal(mug, draft) == []
