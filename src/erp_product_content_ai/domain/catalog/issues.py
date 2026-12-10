"""Data issues: defects in the ERP data found by normalization (RN-01).

Severity policy:
- Only ``missing_attribute`` for a *required* attribute is BLOCKING (RN-01).
- Every other issue is a WARNING. When an issue makes a value unusable
  (``unit_unknown``, ``invalid_value``, ``contradictory_attribute``), the
  value is discarded; if the attribute was required, the completeness check
  then reports it as ``missing_attribute`` BLOCKING. So RN-01 has a single
  entry point and no value is ever guessed.

``message`` is technical English for logs; ``params`` carries the values so an
interface can word the issue itself (ADR 0010).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from erp_product_content_ai.domain.shared import MessageParams, message_code


class IssueSeverity(StrEnum):
    BLOCKING = "blocking"  # RN-01: product does not go to generation
    WARNING = "warning"


class DataIssue(BaseModel):
    code: str  # an IssueCode value, e.g. "missing_attribute"
    field: str | None = None
    message: str  # technical text in English, for logs and tests; not shown on screens
    severity: IssueSeverity
    params: MessageParams = Field(default_factory=dict)  # the values behind ``message``

    @property
    def message_code(self) -> str:
        """``code`` or ``code.case``: one of ``ISSUE_MESSAGE_CODES``."""
        return message_code(self.code, self.params)


class IssueCode(StrEnum):
    MISSING_ATTRIBUTE = "missing_attribute"  # blocking if required, warning if recommended
    UNKNOWN_ATTRIBUTE = "unknown_attribute"  # ERP name not in any catalog label
    UNKNOWN_CATEGORY = "unknown_category"  # category not in the catalog
    UNIT_UNKNOWN = "unit_unknown"  # measure that cannot be read or converted
    INVALID_VALUE = "invalid_value"  # text attribute with a value that is not text
    CONTRADICTORY_ATTRIBUTE = "contradictory_attribute"  # see contradictions.py


# Every message code normalization can emit (``DataIssue.message_code``, ADR 0010).
ISSUE_MESSAGE_CODES: frozenset[str] = frozenset(
    {
        "missing_attribute.required",
        "missing_attribute.recommended",
        "unknown_attribute",
        "unknown_category",
        "unit_unknown",
        "invalid_value",
        "contradictory_attribute.conflicting_values",
        "contradictory_attribute.out_of_order",
    }
)


def issue(
    code: IssueCode,
    message: str,
    *,
    field: str | None = None,
    severity: IssueSeverity = IssueSeverity.WARNING,
    params: MessageParams | None = None,
) -> DataIssue:
    return DataIssue(
        code=code.value, field=field, message=message, severity=severity, params=params or {}
    )
