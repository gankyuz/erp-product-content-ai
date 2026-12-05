"""RN-02 — fidelity to source attributes.

Implemented: numbers in the text must exist in the source (baseline).
To do in T06: materials/units, cited_attributes consistency, LLM fidelity judge
(warning level, ADR 0006).
"""

from __future__ import annotations

import re

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _to_float(token: str) -> float:
    return float(token.replace(",", "."))


def check_numbers_in_source(p: Product, c: ContentDraft) -> list[ValidationFinding]:
    """RN-02 baseline: every number in the text must exist in the source data.

    Known gaps (T06): unit conversions written by the model ("1,2 m" vs 120 cm),
    numbers written as words, prices/installments.
    """
    allowed: set[float] = set()
    for a in p.attributes:
        for tok in _NUMBER.findall(str(a.value)):
            allowed.add(_to_float(tok))
    for tok in _NUMBER.findall(p.name):
        allowed.add(_to_float(tok))

    out: list[ValidationFinding] = []
    for tok in sorted(set(_NUMBER.findall(c.all_text()))):
        if _to_float(tok) not in allowed:
            out.append(
                ValidationFinding(
                    rule="RN-02",
                    check="numbers_in_source",
                    severity=FindingSeverity.ERROR,
                    message="number not present in source attributes",
                    evidence=tok,
                )
            )
    return out
