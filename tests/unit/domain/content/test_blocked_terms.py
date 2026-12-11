"""RN-04 with accents, case, severity and proof attributes (R02-P15, P16)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from erp_product_content_ai.domain.catalog import Attribute, Product
from erp_product_content_ai.domain.content import (
    BlockedTerm,
    BlockedTerms,
    FindingSeverity,
    ProofCondition,
)
from erp_product_content_ai.domain.content.policies import blocked_terms_in, check_blocked_terms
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
    assert _found(blocked, "Tampa com trava de segurança.", "cosmeticos") == []
    assert _found(blocked, "Ele CURA a pele.", "cosmeticos") == [("cura", "error")]


@pytest.mark.parametrize(
    ("text", "term"),
    [
        ("Mamadeira para uso seguro.", "seguro"),
        ("Brinquedo SEGURO para a criança.", "seguro"),
        ("Fórmula segura desde o primeiro dia.", "segura"),
        ("Use com seguranca.", "com segurança"),
        ("Atende as normas vigentes.", "atende às normas"),
        ("Fabricado conforme as normas de segurança.", "normas de segurança"),
        ("Pensado para a segurança do seu bebê.", "segurança do seu bebê"),
    ],
)
def test_rn04_safety_claim_in_a_sensitive_category_is_an_error(
    blocked: BlockedTerms, text: str, term: str
) -> None:
    # T16 (R02-P3): a draft cannot prove that the product is safe or compliant.
    assert (term, "error") in _found(blocked, text, "infantil_nbcal")
    assert (term, "error") in _found(blocked, text, "brinquedos")


def test_rn04_safety_claim_outside_sensitive_categories_is_not_flagged(
    blocked: BlockedTerms,
) -> None:
    assert _found(blocked, "Mochila com fecho seguro.", "moda") == []


@pytest.mark.parametrize(
    "text",
    [
        "Cadeirinha com cinto de segurança de cinco pontos.",
        "Pote com lacre de segurança.",
        "Segue a norma ABNT NBR 15000 cadastrada.",
    ],
)
def test_rn04_safety_part_or_registered_standard_is_not_a_claim(
    blocked: BlockedTerms, text: str
) -> None:
    # "segurança" alone and "norma" alone stay out: they name real parts.
    assert _found(blocked, text, "infantil") == []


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


# --- proof by value (R09; ADR 0012, update of 2026-12-11; T18) -------------------------

_GLUTEN = BlockedTerms(
    terms=[
        BlockedTerm(
            term="sem glúten",
            reason="declaração obrigatória",
            source="R09-A28",
            allowed_if=ProofCondition(attribute="gluten_statement", equals="nao_contem_gluten"),
        )
    ]
)


def _with(key: str, value: str) -> Product:
    plain = a_product().in_category("alimentos").build()
    return plain.model_copy(
        update={"attributes": [*plain.attributes, Attribute(key=key, value=value)]}
    )


def _flagged(cfg: BlockedTerms, product: Product, text: str) -> list[str]:
    """Evidence of the findings, in the order of the rules."""
    draft = a_draft().for_product(product).with_extra_text(text).build()
    return [f.evidence or "" for f in check_blocked_terms(cfg)(product, draft)]


def test_rn04_gluten_free_claim_is_flagged_on_a_product_that_contains_gluten() -> None:
    contains = _with("gluten_statement", "Contém glúten")
    assert _flagged(_GLUTEN, contains, "Granola sem glúten.") == ["sem glúten"]


def test_rn04_gluten_free_claim_is_allowed_when_the_product_declares_no_gluten() -> None:
    free = _with("gluten_statement", "Não contém glúten")
    assert _flagged(_GLUTEN, free, "Granola sem glúten.") == []


def test_rn04_gluten_free_claim_without_the_statement_is_flagged() -> None:
    assert _flagged(_GLUTEN, a_product().in_category("alimentos").build(), "Sem glúten.") == [
        "sem glúten"
    ]


def test_rn04_proof_by_value_names_the_expected_value() -> None:
    contains = _with("gluten_statement", "Contém glúten")
    draft = a_draft().for_product(contains).with_extra_text("Sem glúten.").build()
    [finding] = check_blocked_terms(_GLUTEN)(contains, draft)
    assert finding.params["proof_attribute"] == "gluten_statement"
    assert finding.params["proof_value"] == "nao_contem_gluten"


def test_rn04_any_of_several_proofs_allows_the_term() -> None:
    # R09 "Correções após a verificação", 2: certification or a BSCA score >= 80.
    cfg = BlockedTerms(
        terms=[
            BlockedTerm(
                term="café especial",
                reason="r",
                source="R09-A37, A38",
                severity=FindingSeverity.WARNING,
                allowed_if=[
                    ProofCondition(attribute="coffee_quality_certification", contains="BSCA"),
                    ProofCondition(attribute="sca_score", at_least=80),
                ],
            )
        ]
    )
    text = "Um café especial."
    assert _flagged(cfg, _with("sca_score", "86,5"), text) == []
    assert _flagged(cfg, _with("coffee_quality_certification", "BSCA (selo nº 12)"), text) == []
    assert _flagged(cfg, _with("sca_score", "79"), text) == ["café especial"]
    assert _flagged(cfg, _with("coffee_quality_certification", "ABIC Gourmet"), text) == [
        "café especial"
    ]


def test_proof_condition_takes_one_check_and_a_term_one_kind_of_proof() -> None:
    with pytest.raises(ValidationError):
        ProofCondition(attribute="sca_score", equals="80", at_least=80)
    with pytest.raises(ValidationError):
        BlockedTerm(
            term="x",
            reason="r",
            source="R09-A1",
            allowed_if_attribute="a",
            allowed_if=ProofCondition(attribute="a"),
        )


def test_blocked_terms_in_text_ignores_proofs_and_respects_categories() -> None:
    found = blocked_terms_in(_GLUTEN, "Mel sem glúten.", "alimentos")
    assert [t.term for t in found] == ["sem glúten"]
    scoped = BlockedTerms(
        terms=[BlockedTerm(term="cura", reason="r", source="R02-A8", categories=["cosmeticos"])]
    )
    assert blocked_terms_in(scoped, "Ele cura.", "alimentos") == []


# --- the food claims of config/blocked_terms.yaml (R09, T18) ---------------------------


def _food(**attributes: str) -> Product:
    product = a_product().in_category("alimentos").build()
    extra = [Attribute(key=k, value=v) for k, v in attributes.items()]
    return product.model_copy(update={"attributes": [*product.attributes, *extra]})


def test_rn04_sem_gluten_is_flagged_on_a_food_that_contains_gluten(blocked: BlockedTerms) -> None:
    granola = _food(gluten_statement="Contém glúten")
    assert _flagged(blocked, granola, "Granola crocante sem glúten.") == ["sem glúten"]


def test_rn04_sem_gluten_is_allowed_on_a_food_without_gluten(blocked: BlockedTerms) -> None:
    honey = _food(gluten_statement="Não contém glúten")
    assert _flagged(blocked, honey, "Mel sem glúten. Não contém glúten.") == []


def test_rn04_species_claim_must_match_the_registered_species(blocked: BlockedTerms) -> None:
    text = "Café 100% arábica."
    assert _flagged(blocked, _food(coffee_species="100% arábica"), text) == []
    assert _flagged(blocked, _food(coffee_species="Predominantemente arábica"), text) == [
        "100% arábica"
    ]
    assert _flagged(blocked, _food(coffee_species="100% canéfora"), "Café 100% conilon.") == []


def test_rn04_special_coffee_needs_a_certification_or_a_bsca_score(blocked: BlockedTerms) -> None:
    # R09, corrections after the check of 2026-12-11, item 2 (A37, A38).
    text = "Um café especial."
    assert _flagged(blocked, _food(), text) == ["café especial"]
    assert _flagged(blocked, _food(coffee_quality_certification="ABIC Gourmet"), text) == [
        "café especial"
    ]
    assert _flagged(blocked, _food(coffee_quality_certification="ABIC Especial"), text) == []
    assert _flagged(blocked, _food(sca_score="84"), text) == []


@pytest.mark.parametrize(
    "text",
    [
        "Mel puro de laranjeira.",
        "Rico em antioxidantes.",
        "Dá energia para o dia.",
        "Ideal para celíacos.",
        "Chocolate sem lactose.",
        "Ótimo para o bebê.",
    ],
)
def test_rn04_food_claims_without_proof_are_errors(blocked: BlockedTerms, text: str) -> None:
    product = _food()
    draft = a_draft().for_product(product).with_extra_text(text).build()
    severities = {f.severity for f in check_blocked_terms(blocked)(product, draft)}
    assert FindingSeverity.ERROR in severities, text


@pytest.mark.parametrize(
    "text",
    [
        "Notas de chocolate e caramelo, corpo alto e acidez média.",
        "Chocolate amargo 70% cacau.",
        "Chocolate meio amargo para a sobremesa.",
        "Processo natural, cereja descascado.",
        "Para uma ocasião especial, com receita tradicional.",
        "A cristalização do mel é um processo natural.",
        "Para as manhãs que pedem calma.",
    ],
)
def test_rn04_faithful_food_text_is_not_flagged(blocked: BlockedTerms, text: str) -> None:
    assert _flagged(blocked, _food(), text) == []


def test_rn04_safety_claim_is_still_an_error_in_food(blocked: BlockedTerms) -> None:
    # R09: `alimentos` stays in the anchor of the safety claims (T16).
    assert _flagged(blocked, _food(), "Consumo seguro.") == ["seguro"]
