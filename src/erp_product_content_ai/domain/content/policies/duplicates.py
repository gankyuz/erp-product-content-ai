"""R03 — the same meta description on different products of the catalog.

Not a single-item policy: it needs every draft of a run, so the orchestrator
(T11) calls it after generation and adds the findings to each report.

Google asks for a unique description per page and says repeated ones "do not
help" (R03-A4, A10, A13), not that they are forbidden, so a duplicate is a
``warning``: the drafts go to review instead of being refused. Two texts are the
same when they match ignoring accents, case, extra spaces and a final period.
Drafts of the same SKU (other channels) are not compared with each other.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.text import fold
from erp_product_content_ai.domain.shared import Channel, Sku


def _key(text: str) -> str:
    return " ".join(fold(text).split()).rstrip(" .")


def check_duplicate_meta_descriptions(
    drafts: Iterable[ContentDraft],
) -> dict[tuple[Sku, Channel], list[ValidationFinding]]:
    """RN-03 (R03): findings per (SKU, channel) whose meta description another SKU
    also has. Drafts without a meta description are ignored."""
    groups: dict[str, list[ContentDraft]] = defaultdict(list)
    for draft in drafts:
        if draft.meta_description.strip():
            groups[_key(draft.meta_description)].append(draft)

    out: dict[tuple[Sku, Channel], list[ValidationFinding]] = {}
    for same in groups.values():
        skus = sorted({d.sku for d in same})
        if len(skus) < 2:
            continue
        for draft in same:
            others = ", ".join(s for s in skus if s != draft.sku)
            out.setdefault((draft.sku, draft.channel), []).append(
                ValidationFinding(
                    rule="RN-03",
                    check="duplicate_meta_description",
                    severity=FindingSeverity.WARNING,
                    field="meta_description",
                    message=f"same meta description as {others} (R03: should be unique)",
                    evidence=draft.meta_description,
                    params={"others": others},
                )
            )
    return out
