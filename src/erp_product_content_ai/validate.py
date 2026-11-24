"""Stage 4 — validate generated content.  Task: T06.

Each check is a pure function returning findings. `validate` runs all of them.
Implemented: RN-03 (lengths), RN-04 (blocked terms), RN-02 numbers (baseline).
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
    """RN-03."""

    def _check(_: NormalizedProduct, c: GeneratedContent) -> list[ValidationFinding]:
        lim = cfg.channels[c.channel]
        rules = [
            ("title", len(c.title), None, lim.title_max),
            ("short_description", len(c.short_description), None, lim.short_description_max),
            ("long_description", len(c.long_description), None, lim.long_description_max),
            ("meta_title", len(c.meta_title), None, lim.meta_title_max),
            (
                "meta_description",
                len(c.meta_description),
                lim.meta_description_min,
                lim.meta_description_max,
            ),
            ("bullets", len(c.bullets), None, lim.bullets_max),
        ]
        out: list[ValidationFinding] = []
        for field, size, lo, hi in rules:
            if size > hi or (lo is not None and size < lo):
                bounds = f"{lo or 0}–{hi}"
                out.append(
                    ValidationFinding(
                        rule="RN-03",
                        check="lengths",
                        severity=FindingSeverity.ERROR,
                        field=field,
                        message=f"{field} has {size}, allowed {bounds} for {c.channel}",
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
