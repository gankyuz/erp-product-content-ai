"""Content policies (stage 4: RN-02, RN-03, RN-04) and routing (stage 5: RN-05, RN-06).

Each policy is a pure function; :class:`PolicySet` composes them per channel.
"""

from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.policies.blocked_terms import check_blocked_terms
from erp_product_content_ai.domain.content.policies.fidelity import check_numbers_in_source
from erp_product_content_ai.domain.content.policies.lengths import check_lengths
from erp_product_content_ai.domain.content.policies.policy_set import PolicySet
from erp_product_content_ai.domain.content.policies.routing import route

__all__ = [
    "Policy",
    "PolicySet",
    "check_blocked_terms",
    "check_lengths",
    "check_numbers_in_source",
    "route",
]
