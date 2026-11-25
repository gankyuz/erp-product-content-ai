"""Default set of checks used by the pipeline."""

from __future__ import annotations

from erp_product_content_ai.config import BlockedTermsConfig, ChannelsConfig
from erp_product_content_ai.validation.base import Check
from erp_product_content_ai.validation.blocked_terms import check_blocked_terms
from erp_product_content_ai.validation.fidelity import check_numbers_in_source
from erp_product_content_ai.validation.lengths import check_lengths


def default_checks(channels: ChannelsConfig, blocked: BlockedTermsConfig) -> list[Check]:
    return [check_lengths(channels), check_blocked_terms(blocked), check_numbers_in_source]
