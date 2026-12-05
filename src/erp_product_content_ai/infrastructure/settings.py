"""Settings the adapters need, taken from a mapping of environment variables.

This module does not read the environment: ``bootstrap`` reads ``.env`` and
``os.environ`` and passes the mapping in (ADR 0009, section 6). Names follow
``.env.example``. ``LLM_API_KEY`` stays out of ``repr``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from erp_product_content_ai.infrastructure.config import CONFIG_DIR
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection

ODOO_NAMES = ("ODOO_URL", "ODOO_DB", "ODOO_USER", "ODOO_PASSWORD")


class MissingSettingError(RuntimeError):
    """Some environment variables an adapter needs are not set."""

    def __init__(self, names: tuple[str, ...]) -> None:
        super().__init__(f"missing {', '.join(names)} in the environment or .env")
        self.names = names


@dataclass(frozen=True)
class Settings:
    odoo_url: str | None = None
    odoo_db: str | None = None
    odoo_user: str | None = None
    odoo_password: str | None = None
    llm_model: str | None = None
    llm_judge_model: str | None = None
    llm_api_key: str | None = field(default=None, repr=False)
    config_dir: Path = CONFIG_DIR

    @classmethod
    def from_environ(cls, environ: Mapping[str, str | None]) -> Settings:
        def get(name: str) -> str | None:
            return environ.get(name) or None  # empty counts as missing

        return cls(
            odoo_url=get("ODOO_URL"),
            odoo_db=get("ODOO_DB"),
            odoo_user=get("ODOO_USER"),
            odoo_password=get("ODOO_PASSWORD"),
            llm_model=get("LLM_MODEL"),
            llm_judge_model=get("LLM_JUDGE_MODEL"),
            llm_api_key=get("LLM_API_KEY"),
        )

    def odoo_connection(self) -> OdooConnection:
        values = (self.odoo_url, self.odoo_db, self.odoo_user, self.odoo_password)
        missing = tuple(n for n, v in zip(ODOO_NAMES, values, strict=True) if not v)
        if missing:
            raise MissingSettingError(missing)
        url, db, user, password = (v or "" for v in values)
        return OdooConnection(url=url, db=db, user=user, password=password)

    def require_llm_model(self) -> str:
        if not self.llm_model:
            raise MissingSettingError(("LLM_MODEL",))
        return self.llm_model

    def require_llm_judge_model(self) -> str:
        if not self.llm_judge_model:
            raise MissingSettingError(("LLM_JUDGE_MODEL",))
        return self.llm_judge_model

    def require_llm_api_key(self) -> str:
        if not self.llm_api_key:
            raise MissingSettingError(("LLM_API_KEY",))
        return self.llm_api_key
