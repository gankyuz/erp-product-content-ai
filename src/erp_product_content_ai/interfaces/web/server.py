"""Serves the review queue with uvicorn (``erp-content review serve``). The only user of uvicorn."""

from __future__ import annotations

import uvicorn

from erp_product_content_ai.application.use_cases import ReviewContent
from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.interfaces.web.app import create_app

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def serve(
    review: ReviewContent,
    *,
    reviewer: str,
    catalog: CatalogRules,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
) -> None:
    """Blocks until the server stops (Ctrl+C)."""
    app = create_app(review, reviewer=reviewer, catalog=catalog)
    uvicorn.run(app, host=host, port=port, log_level="info")
