"""Review decisions (stages 5–6).

The life cycle of the content (queue, approval, edit, rejection) is the state
of the ``ContentItem`` aggregate; this module keeps the routing decision and
the rejection reasons (RN-08).
"""

from __future__ import annotations

from enum import StrEnum


class ReviewDecision(StrEnum):
    """Outcome of routing (RN-05, RN-06)."""

    AUTO_APPROVED = "auto_approved"
    PENDING = "pending"


class RejectionReason(StrEnum):
    INVENTED_FACT = "invented_fact"
    WRONG_TONE = "wrong_tone"
    GENERIC_TEXT = "generic_text"
    BAD_SOURCE_DATA = "bad_source_data"
    POLICY_VIOLATION = "policy_violation"
    OTHER = "other"
