"""RN-02 — every number and measure in the text exists in the source attributes.

A measure written in another unit is the same measure (``0,35 litro`` for a
capacity of 350 ml, R01/RN-02); a measure that matches no source measure of
its kind, or a number that is in no attribute nor in the product name, is an
error. Numbers written as words ("quase um quilo") are left to the fidelity
judge (``FidelityJudge``, warning level, ADR 0006).

Materials are checked in ``materials.py`` and the ``cited_attributes`` in
``cited_attributes.py``.
"""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.quantities import SourceQuantities, quantities


def check_numbers_in_source(p: Product, c: ContentDraft) -> list[ValidationFinding]:
    """RN-02: numbers and measures of the text, in any unit, exist in the source.

    Known gaps: numbers written as words, prices and installments (the judge's).
    """
    source = SourceQuantities.of(p)
    invented = {q.text for q in quantities(c.all_text()) if not source.allows(q)}
    return [
        ValidationFinding(
            rule="RN-02",
            check="numbers_in_source",
            severity=FindingSeverity.ERROR,
            message="number or measure not present in source attributes, in any unit",
            evidence=text,
            params={"quantity": text},
        )
        for text in sorted(invented)
    ]
