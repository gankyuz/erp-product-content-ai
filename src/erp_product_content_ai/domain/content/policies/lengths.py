"""RN-03 — channel length limits; meta tags only when empty, degenerate or broken (R03)."""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.rules import ChannelRules
from erp_product_content_ai.domain.shared import CASE, ParamValue


def check_lengths(cfg: ChannelRules) -> Policy:
    """RN-03. Channel limits are errors; meta tags only for empty/degenerate/broken."""

    def _finding(field: str, message: str, case: str, **values: ParamValue) -> ValidationFinding:
        return ValidationFinding(
            rule="RN-03",
            check="lengths",
            severity=FindingSeverity.ERROR,
            field=field,
            message=message,
            params={CASE: case, "field": field, **values},
        )

    def _check(_: Product, c: ContentDraft) -> list[ValidationFinding]:
        lim = cfg.channels[c.channel]
        out: list[ValidationFinding] = []
        for field, size, hi in [
            ("title", len(c.title), lim.title_max),
            ("short_description", len(c.short_description), lim.short_description_max),
            ("long_description", len(c.long_description), lim.long_description_max),
            ("bullets", len(c.bullets), lim.bullets_max),
        ]:
            if size > hi:
                out.append(
                    _finding(
                        field,
                        f"{field} has {size}, max {hi} for {c.channel}",
                        "over_limit",
                        size=size,
                        max=hi,
                        channel=c.channel.value,
                    )
                )
        total = sum(len(b) for b in c.bullets)
        if lim.bullets_total_max is not None and total > lim.bullets_total_max:
            out.append(
                _finding(
                    "bullets",
                    f"bullets have {total} characters together, max {lim.bullets_total_max} "
                    f"for {c.channel}",
                    "bullets_total",
                    size=total,
                    max=lim.bullets_total_max,
                    channel=c.channel.value,
                )
            )

        meta = lim.meta
        if meta is None:
            return out
        if not c.meta_title.strip():
            out.append(_finding("meta_title", "meta title is empty", "meta_empty"))
        if not c.meta_description.strip():
            out.append(_finding("meta_description", "meta description is empty", "meta_empty"))
        elif len(c.meta_description.split()) < meta.description_min_words:
            out.append(
                _finding(
                    "meta_description",
                    f"meta description has fewer than {meta.description_min_words} words",
                    "meta_few_words",
                    size=len(c.meta_description.split()),
                    min=meta.description_min_words,
                )
            )
        if len(c.meta_title) > meta.title_hard_max:
            out.append(
                _finding(
                    "meta_title",
                    f"meta title above hard max {meta.title_hard_max}",
                    "meta_hard_max",
                    size=len(c.meta_title),
                    max=meta.title_hard_max,
                )
            )
        if len(c.meta_description) > meta.description_hard_max:
            out.append(
                _finding(
                    "meta_description",
                    f"meta description above hard max {meta.description_hard_max}",
                    "meta_hard_max",
                    size=len(c.meta_description),
                    max=meta.description_hard_max,
                )
            )
        return out

    return _check
