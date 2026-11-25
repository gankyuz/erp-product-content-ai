"""Validation engine. Stage 4.

A check is a pure function (product, content) -> findings. `validate` runs a
list of checks and builds the report.
"""

from __future__ import annotations

from collections.abc import Callable

from erp_product_content_ai.domain import (
    GeneratedContent,
    NormalizedProduct,
    ValidationFinding,
    ValidationReport,
)

Check = Callable[[NormalizedProduct, GeneratedContent], list[ValidationFinding]]


def validate(
    product: NormalizedProduct, content: GeneratedContent, checks: list[Check]
) -> ValidationReport:
    findings = [f for check in checks for f in check(product, content)]
    return ValidationReport(sku=content.sku, channel=content.channel, findings=findings)
