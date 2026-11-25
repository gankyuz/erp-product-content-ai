"""Connection settings for the Odoo external API."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OdooConnection:
    url: str
    db: str
    user: str
    password: str
