"""RN-04 with accents, case, severity and proof attributes (R02-P15, P16)."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.catalog import Attribute
from erp_product_content_ai.domain.content import (
    BlockedTerm,
    BlockedTerms,
    FindingSeverity,
)
from erp_product_content_ai.domain.content.policies import check_blocked_terms
from tests.builders import a_draft, a_product


def _found(blocked: BlockedTerms, text: str, category: str = "cozinha") -> list[tuple[str, str]]:
    product = a_product().in_category(category).build()
    draft = a_draft().for_product(product).with_extra_text(text).build()
    return [
        (f.evidence or "", f.severity.value) for f in check_blocked_terms(blocked)(product, draft)
    ]


@pytest.mark.parametrize(
    "text",
    ["Fórmula hipoalergenica.", "HIPOALERGÊNICA para todos.", "Hipoalergênica e suave."],
)
def test_rn04_match_ignores_accents_and_case(blocked: BlockedTerms, text: str) -> None:
    assert _found(blocked, text, "cosmeticos") == [("hipoalergênica", "error")]


def test_rn04_whole_word_cura_does_not_match_curativo(blocked: BlockedTerms) -> None:
    assert _found(blocked, "Acompanha um curativo adesivo.", "cosmeticos") == []
    assert _found(blocked, "Garante segurança no uso.", "cosmeticos") == []
    assert _found(blocked, "Ele CURA a pele.", "cosmeticos") == [("cura", "error")]


def test_rn04_environmental_claim_is_a_warning(blocked: BlockedTerms) -> None:
    # R02-P14: as error it would block a truly recyclable package.
    assert _found(blocked, "Embalagem reciclavel.") == [("reciclável", "warning")]


def test_rn04_superlative_and_expert_endorsement_are_warnings(blocked: BlockedTerms) -> None:
    # R02-P12 (puffing may be tolerated) and P17 (warning in every category).
    assert _found(blocked, "O melhor do mercado.") == [("o melhor do mercado", "warning")]
    assert _found(blocked, "Recomendado por médicos.") == [("recomendado por médicos", "warning")]


def test_rn04_term_that_needs_proof_is_allowed_with_the_attribute(blocked: BlockedTerms) -> None:
    text = "Produto dermatologicamente testado."
    plain = a_product().in_category("cosmeticos").build()
    draft = a_draft().for_product(plain).with_extra_text(text).build()
    assert [f.evidence for f in check_blocked_terms(blocked)(plain, draft)] == [
        "dermatologicamente testado"
    ]

    proven = plain.model_copy(
        update={
            "attributes": [*plain.attributes, Attribute(key="dermatologically_tested", value="sim")]
        }
    )
    assert check_blocked_terms(blocked)(proven, draft) == []


@pytest.mark.parametrize("value", [False, "não", "Nao", "", "0"])
def test_rn04_proof_attribute_saying_no_is_not_a_proof(value: str | bool) -> None:
    cfg = BlockedTerms(
        terms=[
            BlockedTerm(
                term="garantia vitalícia",
                reason="r",
                source="R02-A5 (P13)",
                allowed_if_attribute="lifetime_warranty",
            )
        ]
    )
    plain = a_product().build()
    product = plain.model_copy(
        update={"attributes": [*plain.attributes, Attribute(key="lifetime_warranty", value=value)]}
    )
    draft = a_draft().for_product(product).with_extra_text("Com garantia vitalícia.").build()
    [finding] = check_blocked_terms(cfg)(product, draft)
    assert finding.severity == FindingSeverity.ERROR
    assert "lifetime_warranty" in finding.message


def test_rn04_severity_defaults_to_error() -> None:
    assert BlockedTerm(term="x", reason="r", source="R02-A1").severity == FindingSeverity.ERROR
