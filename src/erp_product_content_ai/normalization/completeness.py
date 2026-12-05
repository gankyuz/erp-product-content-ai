"""Required and recommended attributes per category (RN-01).

Lists come from ``config/catalog.yaml`` (sources in R05). An attribute counts as
missing when it has no usable value after cleanup: absent, empty, or dropped
by an earlier issue (``unit_unknown``, ``invalid_value``,
``contradictory_attribute``), which the message points to.
"""

from __future__ import annotations

from collections.abc import Sequence

from erp_product_content_ai.domain import DataIssue, IssueSeverity, NormalizedAttribute
from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.normalization.issues import IssueCode, issue


def check_completeness(
    attributes: Sequence[NormalizedAttribute],
    category: str,
    catalog: CatalogRules,
    earlier: Sequence[DataIssue] = (),
) -> list[DataIssue]:
    """``missing_attribute``: BLOCKING for required (RN-01), warning for recommended."""
    present = {a.key for a in attributes}
    issues: list[DataIssue] = []
    for level, keys, severity in (
        ("required", catalog.required_for(category), IssueSeverity.BLOCKING),
        ("recommended", catalog.recommended_for(category), IssueSeverity.WARNING),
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
                )
            )
    return issues


def _message(key: str, level: str, earlier: Sequence[DataIssue]) -> str:
    causes = sorted({i.code for i in earlier if i.field == key})
    if causes:
        return f"{level} attribute {key} has no usable value (see {', '.join(causes)})"
    return f"{level} attribute {key} is missing"
