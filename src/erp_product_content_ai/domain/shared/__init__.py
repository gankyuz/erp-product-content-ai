"""Shared kernel: value objects used by every context. Depends on nothing."""

from erp_product_content_ai.domain.shared.channel import Channel
from erp_product_content_ai.domain.shared.errors import DomainError
from erp_product_content_ai.domain.shared.params import (
    CASE,
    MessageParams,
    ParamValue,
    message_code,
)
from erp_product_content_ai.domain.shared.sku import Sku

__all__ = [
    "CASE",
    "Channel",
    "DomainError",
    "MessageParams",
    "ParamValue",
    "Sku",
    "message_code",
]
