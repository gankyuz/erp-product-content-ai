"""RN-02 — ``cited_attributes`` must agree with the text.

The model lists the attribute keys it used (``ContentDraft.cited_attributes``).

- A cited key that the product does not have, or whose value does not appear in
  the text, is a ``warning``: the declaration is wrong, and a wrong declaration
  hides what the text really rests on. The text itself is checked by the other
  RN-02 policies, so this does not block (it sends the draft to review, RN-05).
- An attribute used in the text but not cited is **not** a finding (decision of
  T06): it is an incomplete declaration, not an invention, and telling "used"
  apart from a coincidence in free text is a heuristic, so flagging it would
  fill the review queue with noise.

"Appears in the text" is lenient on purpose: a measure appears when its value is
written in any unit (``0,35 l`` for 350 ml); a text value appears when any of its
words (articles and prepositions aside) is in the text, ignoring accents and case;
a yes/no value always counts as used.
"""

from __future__ import annotations

import re

from erp_product_content_ai.domain.catalog import Attribute, Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.quantities import (
    Quantity,
    attribute_measure,
)
from erp_product_content_ai.domain.content.policies.quantities import (
    quantities as find_quantities,
)
from erp_product_content_ai.domain.content.policies.text import FUNCTION_WORDS, fold
from erp_product_content_ai.domain.shared import CASE


def _used(attribute: Attribute, text: str, quantities: list[Quantity]) -> bool:
    if isinstance(attribute.value, bool):
        return True
    measure = attribute_measure(attribute)
    if measure is not None:
        value = attribute.value  # a bare "350" also cites a capacity of 350 ml
        return any(q.measure == measure or q.number == value for q in quantities)
    words = set(re.findall(r"\w+", fold(str(attribute.value)))) - FUNCTION_WORDS
    present = set(re.findall(r"\w+", fold(text)))
    return bool(words & present)


def check_cited_attributes(p: Product, c: ContentDraft) -> list[ValidationFinding]:
    """RN-02: every cited attribute exists and is used in the text (warning)."""
    text = c.all_text()
    found = list(find_quantities(text))
    out: list[ValidationFinding] = []
    for key in dict.fromkeys(c.cited_attributes):
        attribute = p.attribute(key)
        if attribute is None:
            case, message = "not_in_product", "cited attribute is not in the product data"
        elif not _used(attribute, text, found):
            case, message = "not_used", "cited attribute is not used in the text"
        else:
            continue
        out.append(
            ValidationFinding(
                rule="RN-02",
                check="cited_attributes",
                severity=FindingSeverity.WARNING,
                field="cited_attributes",
                message=message,
                evidence=key,
                params={CASE: case, "attribute": key},
            )
        )
    return out
