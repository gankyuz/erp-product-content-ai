"""RN-04 — blocked terms from config/blocked_terms.yaml (R02).

Known gap (T06): literal match, no accent or inflection handling.
"""

from __future__ import annotations

import re

from erp_product_content_ai.config import BlockedTermsConfig
from erp_product_content_ai.domain import (
    FindingSeverity,
    GeneratedContent,
    NormalizedProduct,
    ValidationFinding,
)
from erp_product_content_ai.validation.base import Check


def check_blocked_terms(cfg: BlockedTermsConfig) -> Check:
    """RN-04. Case-insensitive, whole-word match."""

    def _check(p: NormalizedProduct, c: GeneratedContent) -> list[ValidationFinding]:
        text = c.all_text().lower()
        out: list[ValidationFinding] = []
        for t in cfg.terms:
            if t.categories is not None and p.category not in t.categories:
                continue
            if re.search(rf"\b{re.escape(t.term.lower())}\b", text):
                out.append(
                    ValidationFinding(
                        rule="RN-04",
                        check="blocked_terms",
                        severity=FindingSeverity.ERROR,
                        message=f"blocked term: {t.reason}",
                        evidence=t.term,
                    )
                )
        return out

    return _check
