"""Typed failures of a model call, for the orchestrator's retry policy (ADR 0002, T11).

``transient`` says whether a new attempt of the *same call* may succeed (R07-A18,
A19). A structurally invalid answer is not a validation error: there is no draft
to repair (RN-09), so it is reported apart.
"""

from __future__ import annotations

from typing import ClassVar


class GenerationError(RuntimeError):
    """A model call failed; nothing was generated."""

    transient: ClassVar[bool] = False


class RateLimitedError(GenerationError):
    """429: wait ``retry_after`` seconds (None when the API did not say) and try again."""

    transient = True

    def __init__(self, message: str, *, retry_after: float | None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class TransientProviderError(GenerationError):
    """5xx, timeout or connection failure: try again with exponential backoff."""

    transient = True


class ModelUnavailableError(GenerationError):
    """404 or 400 for a model that does not exist or was decommissioned (R07-A20).

    Stops the run: retrying cannot help, the model ID in ``LLM_MODEL`` must change
    (ADR 0002, plan for decommissioned models).
    """

    def __init__(self, message: str, *, model: str) -> None:
        super().__init__(message)
        self.model = model


class InvalidStructuredOutputError(GenerationError):
    """The answer is not a JSON object of the expected schema (cut short, empty or
    rejected by the API). R07 proposes one new attempt, then recording the failure;
    it counts against "valid structured output (%)" in ADR 0002."""

    transient = True


class ProviderRequestError(GenerationError):
    """Any other rejected request (401, 403, 413, other 400s): retrying will not help."""
