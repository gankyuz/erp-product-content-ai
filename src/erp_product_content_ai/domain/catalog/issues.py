"""Data issues: defects in the ERP data found by normalization (RN-01).

Severity policy:
- Only ``missing_attribute`` for a *required* attribute is BLOCKING (RN-01).
- Every other issue is a WARNING. When an issue makes a value unusable
  (``unit_unknown``, ``invalid_value``, ``contradictory_attribute``), the
  value is discarded; if the attribute was required, the completeness check
  then reports it as ``missing_attribute`` BLOCKING. So RN-01 has a single
  entry point and no value is ever guessed.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class IssueSeverity(StrEnum):
    BLOCKING = "blocking"  # RN-01: product does not go to generation
    WARNING = "warning"


class DataIssue(BaseModel):
    code: str  # an IssueCode value, e.g. "missing_attribute"
    field: str | None = None
    message: str
    severity: IssueSeverity


class IssueCode(StrEnum):
    MISSING_ATTRIBUTE = "missing_attribute"  # blocking if required, warning if recommended
    UNKNOWN_ATTRIBUTE = "unknown_attribute"  # ERP name not in any catalog label
    UNKNOWN_CATEGORY = "unknown_category"  # category not in the catalog
    UNIT_UNKNOWN = "unit_unknown"  # measure that cannot be read or converted
    INVALID_VALUE = "invalid_value"  # text attribute with a value that is not text
    CONTRADICTORY_ATTRIBUTE = "contradictory_attribute"  # see contradictions.py


def issue(
    code: IssueCode,
    message: str,
    *,
    field: str | None = None,
    severity: IssueSeverity = IssueSeverity.WARNING,
) -> DataIssue:
    return DataIssue(code=code.value, field=field, message=message, severity=severity)
