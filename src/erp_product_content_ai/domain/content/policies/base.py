"""A policy is a pure function (product, draft) -> findings (stage 4).

Policies are combined with :class:`PolicySet`, which builds the report.
"""

from __future__ import annotations

from collections.abc import Callable

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import ValidationFinding

Policy = Callable[[Product, ContentDraft], list[ValidationFinding]]
