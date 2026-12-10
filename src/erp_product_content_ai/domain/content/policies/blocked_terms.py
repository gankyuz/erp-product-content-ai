"""RN-04 — blocked terms from config/blocked_terms.yaml (R02).

Matching ignores accents and case (R02-P16): ``"hipoalergenico"`` and
``"HIPOALERGÊNICO"`` both match the term ``hipoalergênico``. It is whole-word,
so ``cura`` does not match ``curativo`` nor ``segurança``. Inflections are not
derived by a suffix rule, which would turn ``cura`` into ``curativo`` or
``curador``: each inflection the research names is its own term in the YAML.

Each term carries its severity (``error`` by default, ``warning`` where R02
recommends it) and may be allowed when the product has the attribute that
proves it (R02-P15).
"""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import ValidationFinding
from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.policies.text import fold, word_pattern
from erp_product_content_ai.domain.content.rules import BlockedTerm, BlockedTerms
from erp_product_content_ai.domain.shared import MessageParams

# Values that mean "no" in a proof attribute (an ERP checkbox or a typed answer).
_NO = frozenset({"", "nao", "no", "false", "0", "n"})


def has_proof(product: Product, attribute: str) -> bool:
    """The product has ``attribute`` filled with something other than "no"."""
    found = product.attribute(attribute)
    if found is None or found.value is False:
        return False
    return fold(str(found.value)).strip() not in _NO


def _applies(term: BlockedTerm, product: Product) -> bool:
    if term.categories is not None and product.category not in term.categories:
        return False
    return term.allowed_if_attribute is None or not has_proof(product, term.allowed_if_attribute)


def _params(term: BlockedTerm) -> MessageParams:
    params: MessageParams = {"term": term.term, "reason": term.reason, "source": term.source}
    if term.allowed_if_attribute:
        params["proof_attribute"] = term.allowed_if_attribute
    return params


def check_blocked_terms(cfg: BlockedTerms) -> Policy:
    """RN-04. Accent- and case-insensitive, whole-word match."""
    patterns = [(t, word_pattern(t.term)) for t in cfg.terms]

    def _check(p: Product, c: ContentDraft) -> list[ValidationFinding]:
        text = fold(c.all_text())
        out: list[ValidationFinding] = []
        for term, pattern in patterns:
            if _applies(term, p) and pattern.search(text):
                proof = (
                    f" (allowed with the attribute {term.allowed_if_attribute!r})"
                    if term.allowed_if_attribute
                    else ""
                )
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
