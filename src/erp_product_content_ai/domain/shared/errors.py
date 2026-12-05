"""Errors raised when a business rule is broken."""

from __future__ import annotations


class DomainError(Exception):
    """A business rule refused the operation (invalid transition, invalid input)."""
