"""Stage 2 — clean attributes and detect data issues (RN-01)."""

from erp_product_content_ai.normalization.normalize import REQUIRED_ATTRIBUTES, normalize

__all__ = ["REQUIRED_ATTRIBUTES", "normalize"]
