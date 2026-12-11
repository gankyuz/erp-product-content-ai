"""RN-04 — blocked terms from config/blocked_terms.yaml (R02).

Matching ignores accents and case (R02-P16): ``"hipoalergenico"`` and
``"HIPOALERGÊNICO"`` both match the term ``hipoalergênico``. It is whole-word,
so ``cura`` does not match ``curativo`` nor ``segurança``. Inflections are not
derived by a suffix rule, which would turn ``cura`` into ``curativo`` or
``curador``: each inflection the research names is its own term in the YAML.

Each term carries its severity (``error`` by default, ``warning`` where R02
recommends it) and may be allowed when the product has the attribute that
proves it (R02-P15) or, since T18, when that attribute has a given value
(``allowed_if: {attribute, equals}``, R09): "sem glúten" only for a product
whose gluten statement says it contains none.
"""

from __future__ import annotations

import re

from erp_product_content_ai.domain.catalog import Product, same_value
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import ValidationFinding
from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.policies.text import fold, word_pattern
from erp_product_content_ai.domain.content.rules import BlockedTerm, BlockedTerms, ProofCondition
from erp_product_content_ai.domain.shared import MessageParams

# Values that mean "no" in a proof attribute (an ERP checkbox or a typed answer).
_NO = frozenset({"", "nao", "no", "false", "0", "n"})


def has_proof(product: Product, proof: ProofCondition | str) -> bool:
    """The product meets ``proof`` (see ``ProofCondition``). A plain key means the
    attribute filled with something other than "no"."""
    condition = ProofCondition(attribute=proof) if isinstance(proof, str) else proof
    found = product.attribute(condition.attribute)
    if found is None or found.value is False:
        return False
    value = str(found.value)
    if condition.equals is not None:
        return same_value(value, condition.equals)
    if condition.contains is not None:
        return _slug(condition.contains) in _slug(value)
    if condition.at_least is not None:
        number = _number(value)
        return number is not None and number >= condition.at_least
    return fold(value).strip() not in _NO


def _slug(text: str) -> str:
    return "_" + re.sub(r"[^0-9a-z]+", "_", fold(text)).strip("_") + "_"


def _number(text: str) -> float | None:
    """The first number of ``text`` ("86,5 pontos" -> 86.5); None if there is none."""
    match = re.search(r"\d+(?:[.,]\d+)?", text)
    return float(match[0].replace(",", ".")) if match else None


def _in_category(term: BlockedTerm, category: str) -> bool:
    return term.categories is None or category in term.categories


def _applies(term: BlockedTerm, product: Product) -> bool:
    if not _in_category(term, product.category):
        return False
    return not term.proofs or not any(has_proof(product, p) for p in term.proofs)


def _params(term: BlockedTerm) -> MessageParams:
    params: MessageParams = {"term": term.term, "reason": term.reason, "source": term.source}
    if term.proofs:
        first = term.proofs[0]
        params["proof_attribute"] = first.attribute
        if (value := _expected(first)) is not None:
            params["proof_value"] = value
        if len(term.proofs) > 1:
            params["other_proofs"] = len(term.proofs) - 1
    return params


def _expected(proof: ProofCondition) -> str | None:
    if proof.equals is not None:
        return proof.equals
    if proof.contains is not None:
        return proof.contains
    if proof.at_least is not None:
        return f">= {proof.at_least:g}"
    return None


def _proof_note(proofs: tuple[ProofCondition, ...]) -> str:
    if not proofs:
        return ""
    described = [
        f"{p.attribute!r}" + (f" {value}" if (value := _expected(p)) else "") for p in proofs
    ]
    return f" (allowed with {' or '.join(described)})"


def blocked_terms_in(cfg: BlockedTerms, text: str, category: str) -> list[BlockedTerm]:
    """The terms of ``category`` found in ``text``, whatever proof they accept.

    For text that belongs to no product (an entry of the knowledge base, ADR
    0011, B.4): there is no attribute to prove anything, so every term counts.
    """
    folded = fold(text)
    return [
        t for t in cfg.terms if _in_category(t, category) and word_pattern(t.term).search(folded)
    ]


def check_blocked_terms(cfg: BlockedTerms) -> Policy:
    """RN-04. Accent- and case-insensitive, whole-word match."""
    patterns = [(t, word_pattern(t.term)) for t in cfg.terms]

    def _check(p: Product, c: ContentDraft) -> list[ValidationFinding]:
        text = fold(c.all_text())
        out: list[ValidationFinding] = []
        for term, pattern in patterns:
            if _applies(term, p) and pattern.search(text):
                proof = _proof_note(term.proofs)
                out.append(
                    ValidationFinding(
                        rule="RN-04",
                        check="blocked_terms",
                        severity=term.severity,
                        message=f"blocked term: {term.reason}{proof}",
                        evidence=term.term,
                        params=_params(term),
                    )
                )
        return out

    return _check
