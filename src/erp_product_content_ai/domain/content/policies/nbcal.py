"""R02-S2 — infant formulas, baby food, bottles, teats and pacifiers (``infantil_nbcal``).

Law 11.265/2006 (NBCAL) restricts or forbids the commercial promotion of these
products (R02-A27, A29) and forbids suggesting that a product resembles breast
milk or the breast (art. 10, R02-A37). In this category:

- **similarity with breastfeeding**: a word about the breast, the nipple or breast
  milk is a ``warning`` (``nbcal_similarity``). The exact phrases of R02-P9 are
  ``error`` in config/blocked_terms.yaml; this catches the variations ("bico
  parecido com o seio") for the reviewer;
- **promotional text**: a persuasive marker is an ``error`` (``nbcal_promotion``),
  so the draft goes to the repair (RN-09) and cannot be approved, nor edited by a
  person, while it has one (T16, human decision of 2026-12-06);
- **mandatory notice** (art. 5, R02-A28): which Ministry of Health sentence the
  text must carry depends on the product type: formulas and milks (art. 2, II
  and III), transition and cereal-based foods (IV), or none for bottles, teats
  and pacifiers. The catalog has no attribute for that type, so the type is not
  guessed: every draft of the category gets a ``warning`` (``nbcal_notice``)
  asking the reviewer to check the notice. What the catalog would need: an
  attribute such as ``nbcal_type`` (formula, milk, transition food, bottle or
  teat, pacifier); with it, the notice can be required, as an error, by type.

ASSUMPTION: the word lists below are the project's lexical approximation of the
law, not a legal reading (R02-S2 asks for a legal check). The two warnings never
block: they send the draft to the human queue, where this category always goes
anyway (RN-05, sensitive category).
"""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.text import find_any, find_phrase

NBCAL_CATEGORIES = frozenset({"infantil_nbcal"})

# R02-A28: the two sentences of art. 5 (II and III; IV).
NOTICE_FORMULA_AND_MILK = (
    "O Ministério da Saúde informa: o aleitamento materno evita infecções e alergias "
    "e é recomendado até os 2 (dois) anos de idade ou mais"
)
NOTICE_TRANSITION_FOOD = (
    "O Ministério da Saúde informa: após os 6 (seis) meses de idade continue "
    "amamentando seu filho e ofereça novos alimentos"
)

# R02-A37 (art. 10): breast, nipple, breast milk. "materno" alone is left out: the
# mandatory notice itself says "aleitamento materno".
SIMILARITY_WORDS = (
    "seio",
    "seios",
    "mamilo",
    "mamilos",
    "peito",
    "peitos",
    "mama",
    "mamas",
    "leite materno",
    "leite da mãe",
    "amamentação natural",
)

# R02-S2 / A27: persuasive markers meant to induce the purchase. ASSUMPTION.
PROMOTION_WORDS = (
    "compre",
    "aproveite",
    "oferta",
    "promoção",
    "desconto",
    "imperdível",
    "garanta já",
    "garanta o seu",
    "não perca",
    "o melhor",
    "a melhor",
    "ideal para",
    "perfeito para",
    "perfeita para",
    "vai adorar",
    "vai amar",
    "mais adequado",
    "mais adequada",
)


def _finding(
    check: str, message: str, evidence: str | None, severity: FindingSeverity
) -> ValidationFinding:
    return ValidationFinding(
        rule="RN-04",
        check=check,
        severity=severity,
        message=message,
        evidence=evidence,
        params={"excerpt": evidence} if evidence else {},
    )


def _warning(check: str, message: str, evidence: str | None) -> ValidationFinding:
    return _finding(check, message, evidence, FindingSeverity.WARNING)


def check_nbcal(p: Product, c: ContentDraft) -> list[ValidationFinding]:
    """R02-S2, for products of ``NBCAL_CATEGORIES`` only."""
    if p.category not in NBCAL_CATEGORIES:
        return []
    text = c.all_text()
    out: list[ValidationFinding] = []
    similar = find_any(SIMILARITY_WORDS, text)
    if similar is not None:
        out.append(
            _warning(
                "nbcal_similarity",
                "may suggest similarity with breast milk or the breast "
                "(Law 11.265/2006, art. 10; R02-A37)",
                similar,
            )
        )
    promotion = find_any(PROMOTION_WORDS, text)
    if promotion is not None:
        out.append(
            _finding(
                "nbcal_promotion",
                "promotional text in a product whose promotion the law restricts (R02-S2, A27)",
                promotion,
                FindingSeverity.ERROR,
            )
        )
    notice = find_phrase(NOTICE_FORMULA_AND_MILK, text) or find_phrase(NOTICE_TRANSITION_FOOD, text)
    out.append(
        _warning(
            "nbcal_notice",
            "check the Ministry of Health notice of Law 11.265/2006, art. 5 (R02-A28): "
            "formulas and milks need the breastfeeding sentence, transition foods the "
            "'after 6 months' one, bottles, teats and pacifiers none; the catalog has "
            "no product type to decide it",
            notice,
        )
    )
    return out
