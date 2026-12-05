"""RN-04 — blocked terms from config/blocked_terms.yaml (R02).

Known gap (T06): literal match, no accent or inflection handling.
"""

from __future__ import annotations

import re

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.rules import BlockedTerms


def check_blocked_terms(cfg: BlockedTerms) -> Policy:
    """RN-04. Case-insensitive, whole-word match."""

    def _check(p: Product, c: ContentDraft) -> list[ValidationFinding]:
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
