"""Content policies (stage 4: RN-02, RN-03, RN-04) and routing (stage 5: RN-05, RN-06).

Each policy is a pure function; :class:`PolicySet` composes them per channel.
``check_duplicate_meta_descriptions`` looks at many drafts at once (R03, T11).
"""

from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.policies.blocked_terms import (
    blocked_terms_in,
    check_blocked_terms,
)
from erp_product_content_ai.domain.content.policies.cited_attributes import check_cited_attributes
from erp_product_content_ai.domain.content.policies.duplicates import (
    check_duplicate_meta_descriptions,
)
from erp_product_content_ai.domain.content.policies.fidelity import check_numbers_in_source
from erp_product_content_ai.domain.content.policies.lengths import check_lengths
from erp_product_content_ai.domain.content.policies.materials import (
    KNOWN_MATERIALS,
    check_materials_in_source,
)
from erp_product_content_ai.domain.content.policies.nbcal import NBCAL_CATEGORIES, check_nbcal
from erp_product_content_ai.domain.content.policies.policy_set import PolicySet
from erp_product_content_ai.domain.content.policies.routing import (
    Routing,
    RoutingReason,
    RoutingReasonCode,
    route,
)

__all__ = [
    "KNOWN_MATERIALS",
    "NBCAL_CATEGORIES",
    "Policy",
    "Routing",
    "RoutingReason",
    "RoutingReasonCode",
    "PolicySet",
    "blocked_terms_in",
    "check_blocked_terms",
    "check_cited_attributes",
    "check_duplicate_meta_descriptions",
    "check_lengths",
    "check_materials_in_source",
    "check_nbcal",
    "check_numbers_in_source",
    "route",
]
