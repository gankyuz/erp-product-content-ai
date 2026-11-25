"""Stage 4 — validate generated content.  Task: T06.

Each check is a pure function returning findings. `validate` runs all of them.
Implemented: RN-03 (lengths; meta tags per R03), RN-04 (blocked terms), RN-02 numbers
(baseline).
To do in T06: RN-02 materials/units, cited_attributes consistency, duplicate
detection, LLM-based fidelity judge (warning level).
"""

from __future__ import annotations

import re
from collections.abc import Callable

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.contracts import (
    FindingSeverity,
    GeneratedContent,
    NormalizedProduct,
    ValidationFinding,
    ValidationReport,
)

Check = Callable[[NormalizedProduct, GeneratedContent], list[ValidationFinding]]

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _to_float(token: str) -> float:
    return float(token.replace(",", "."))


def check_lengths(cfg: ChannelsConfig) -> Check:
    """RN-03. Channel limits are errors; meta tags only for empty/degenerate/broken."""

    def _finding(field: str, message: str) -> ValidationFinding:
        return ValidationFinding(
            rule="RN-03",
            check="lengths",
            severity=FindingSeverity.ERROR,
            field=field,
            message=message,
        )

    def _check(_: NormalizedProduct, c: GeneratedContent) -> list[ValidationFinding]:
        lim = cfg.channels[c.channel]
        out: list[ValidationFinding] = []
        for field, size, hi in [
            ("title", len(c.title), lim.title_max),
            ("short_description", len(c.short_description), lim.short_description_max),
            ("long_description", len(c.long_description), lim.long_description_max),
            ("bullets", len(c.bullets), lim.bullets_max),
        ]:
            if size > hi:
                out.append(_finding(field, f"{field} has {size}, max {hi} for {c.channel}"))

        meta = lim.meta
        if meta is None:
            return out
        if not c.meta_title.strip():
            out.append(_finding("meta_title", "meta title is empty"))
        if not c.meta_description.strip():
            out.append(_finding("meta_description", "meta description is empty"))
        elif len(c.meta_description.split()) < meta.description_min_words:
            out.append(
                _finding(
                    "meta_description",
                    f"meta description has fewer than {meta.description_min_words} words",
                )
            )
        if len(c.meta_title) > meta.title_hard_max:
            out.append(_finding("meta_title", f"meta title above hard max {meta.title_hard_max}"))
        if len(c.meta_description) > meta.description_hard_max:
            out.append(
                _finding(
                    "meta_description",
                    f"meta description above hard max {meta.description_hard_max}",
                )
            )
        return out

    return _check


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


def check_numbers_in_source(p: NormalizedProduct, c: GeneratedContent) -> list[ValidationFinding]:
    """RN-02 baseline: every number in the text must exist in the source data.

    Known gaps (T06): unit conversions written by the model ("1,2 m" vs 120 cm),
    numbers written as words, prices/installments.
    """
    allowed: set[float] = set()
    for a in p.attributes:
        for tok in _NUMBER.findall(str(a.value)):
            allowed.add(_to_float(tok))
    for tok in _NUMBER.findall(p.name):
        allowed.add(_to_float(tok))

    out: list[ValidationFinding] = []
    for tok in sorted(set(_NUMBER.findall(c.all_text()))):
        if _to_float(tok) not in allowed:
            out.append(
                ValidationFinding(
                    rule="RN-02",
                    check="numbers_in_source",
                    severity=FindingSeverity.ERROR,
                    message="number not present in source attributes",
                    evidence=tok,
                )
            )
    return out


def default_checks(channels: ChannelsConfig, blocked: BlockedTermsConfig) -> list[Check]:
    return [check_lengths(channels), check_blocked_terms(blocked), check_numbers_in_source]


def validate(
    product: NormalizedProduct, content: GeneratedContent, checks: list[Check]
) -> ValidationReport:
    findings = [f for check in checks for f in check(product, content)]
    return ValidationReport(sku=content.sku, channel=content.channel, findings=findings)
