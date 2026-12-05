"""Kinds of catalog attribute."""

from __future__ import annotations

from enum import StrEnum


class AttributeKind(StrEnum):
    TEXT = "text"
    LENGTH = "length"
    MASS = "mass"
    VOLUME = "volume"
