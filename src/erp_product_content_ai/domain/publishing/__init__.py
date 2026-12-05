"""Publishing context: what goes to the ERP and the result (RN-07, ADR 0004).

Depends on ``content`` and ``shared``.
"""

from erp_product_content_ai.domain.publishing.fields import ECOMMERCE_FIELDS, NEVER_WRITTEN
from erp_product_content_ai.domain.publishing.result import PublishResult

__all__ = ["ECOMMERCE_FIELDS", "NEVER_WRITTEN", "PublishResult"]
