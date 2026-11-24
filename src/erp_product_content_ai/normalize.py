"""Stage 2 — normalize attributes and detect data issues.  Task: T04."""

from __future__ import annotations

from erp_product_content_ai.contracts import NormalizedProduct, RawProduct

# Minimum attributes per category for generation (RN-01). Extend in T04.
REQUIRED_ATTRIBUTES: dict[str, list[str]] = {
    "default": ["material"],
}


def normalize(product: RawProduct) -> NormalizedProduct:
    """Clean a RawProduct.

    Responsibilities:
    - snake_case attribute keys; drop empty values;
    - split value/unit and convert to canonical units ("50mm" -> 5.0 cm);
    - flag contradictions (e.g. size "P" with 50 cm chest) as DataIssue;
    - flag missing REQUIRED_ATTRIBUTES as BLOCKING (RN-01).
    """
    raise NotImplementedError("T04")
