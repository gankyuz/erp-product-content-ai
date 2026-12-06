"""Review decisions (stages 5–6).

The life cycle of the content (queue, approval, edit, rejection) is the state
of the ``ContentItem`` aggregate; this module keeps the routing decision, the
rejection reasons (RN-08) and who decided, when and how fast (``ReviewStamp``,
ADR 0005; added in T08).
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class ReviewStamp(BaseModel):
    """Who took a review decision, when, and after how long (ADR 0005, SPEC section 6).

    ``review_seconds`` goes from the moment the item was shown to the reviewer to
    the decision; None when the interface did not measure it.
    """

    model_config = ConfigDict(frozen=True)

    reviewer: str = Field(min_length=1)
    decided_at: datetime
    review_seconds: float | None = Field(default=None, ge=0)

    @field_validator("reviewer")
    @classmethod
    def _named(cls, reviewer: str) -> str:
        if not reviewer.strip():
            raise ValueError("a review decision needs the reviewer's name")
        return reviewer.strip()

    @field_validator("decided_at")
    @classmethod
    def _aware(cls, decided_at: datetime) -> datetime:
        if decided_at.tzinfo is None:
            raise ValueError("decided_at needs a time zone")
        return decided_at
