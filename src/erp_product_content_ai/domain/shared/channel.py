"""Sales channels the content is written for."""

from __future__ import annotations

from enum import StrEnum


class Channel(StrEnum):
    SITE = "site"
    MARKETPLACE = "marketplace"
    EMAIL = "email"
