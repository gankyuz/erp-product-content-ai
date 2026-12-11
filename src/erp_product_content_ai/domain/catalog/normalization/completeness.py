"""Required and recommended attributes per category and product type (RN-01).

Lists come from ``config/catalog.yaml`` (sources in R05, R08, R09). The
recommended attributes of the product's type (``product_type``, ADR 0011) are
added to the category's when the value names a type the category lists. An attribute counts as
missing when it has no usable value after cleanup: absent, empty, or dropped
by an earlier issue (``unit_unknown``, ``invalid_value``,
``contradictory_attribute``), which the message points to.
"""

from __future__ import annotations

from collections.abc import Sequence

from erp_product_content_ai.domain.catalog import Attribute, CatalogRules, DataIssue, IssueSeverity
from erp_product_content_ai.domain.catalog.issues import IssueCode, issue
from erp_product_content_ai.domain.catalog.rules import PRODUCT_TYPE
from erp_product_content_ai.domain.shared import CASE, MessageParams


def check_completeness(
    attributes: Sequence[Attribute],
    category: str,
    catalog: CatalogRules,
    earlier: Sequence[DataIssue] = (),
) -> list[DataIssue]:
    """``missing_attribute``: BLOCKING for required (RN-01), warning for recommended."""
    present = {a.key for a in attributes}
    typed = next((a for a in attributes if a.key == PRODUCT_TYPE), None)
    product_type = catalog.product_type_key(category, str(typed.value)) if typed else None
    issues: list[DataIssue] = []
    for level, keys, severity in (
        ("required", catalog.required_for(category), IssueSeverity.BLOCKING),
        ("recommended", catalog.recommended_for(category, product_type), IssueSeverity.WARNING),
    ):
        for key in keys:
            if key in present:
                continue
            issues.append(
                issue(
                    IssueCode.MISSING_ATTRIBUTE,
                    _message(key, level, earlier),
                    field=key,
                    severity=severity,
                    params=_params(key, level, earlier),
                )
            )
    return issues


def _params(key: str, level: str, earlier: Sequence[DataIssue]) -> MessageParams:
    """``causes``: the codes of the earlier issues that dropped the value, comma-separated."""
    causes = sorted({i.code for i in earlier if i.field == key})
    return {CASE: level, "attribute": key, "causes": ",".join(causes)}


def _message(key: str, level: str, earlier: Sequence[DataIssue]) -> str:
    causes = sorted({i.code for i in earlier if i.field == key})
    if causes:
        return f"{level} attribute {key} has no usable value (see {', '.join(causes)})"
    return f"{level} attribute {key} is missing"
