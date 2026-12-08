"""Fluent composition of the deterministic policies for one channel (ADR 0009, 7.3).

    policies = (
        PolicySet.for_channel(Channel.MARKETPLACE, channel_rules)
        .with_lengths()
        .with_title_format()
        .with_blocked_terms(blocked_terms)
        .with_number_fidelity()
        .with_material_fidelity()
        .with_cited_attributes()
        .with_nbcal()
    )
    report = policies.check(product, draft)

``PolicySet.standard_for(channel, channel_rules, blocked_terms)`` is that full
set: every policy, plus the title format where the channel has one.

Immutable: every ``with_*`` returns a new set. ``check`` is the final operation
and fails early when the set is empty or the draft is for another channel.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Self

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import ValidationReport
from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.policies.blocked_terms import check_blocked_terms
from erp_product_content_ai.domain.content.policies.cited_attributes import check_cited_attributes
from erp_product_content_ai.domain.content.policies.fidelity import check_numbers_in_source
from erp_product_content_ai.domain.content.policies.lengths import check_lengths
from erp_product_content_ai.domain.content.policies.materials import check_materials_in_source
from erp_product_content_ai.domain.content.policies.nbcal import check_nbcal
from erp_product_content_ai.domain.content.policies.title_format import check_title_format
from erp_product_content_ai.domain.content.rules import BlockedTerms, ChannelRules
from erp_product_content_ai.domain.shared import Channel, DomainError


@dataclass(frozen=True)
class PolicySet:
    channel: Channel
    channel_rules: ChannelRules
    policies: tuple[tuple[str, Policy], ...] = ()

    @classmethod
    def for_channel(cls, channel: Channel, channel_rules: ChannelRules) -> Self:
        if channel not in channel_rules.channels:
            raise DomainError(f"no channel rules for {channel.value!r}")
        return cls(channel=channel, channel_rules=channel_rules)

    @classmethod
    def standard_for(
        cls, channel: Channel, channel_rules: ChannelRules, blocked_terms: BlockedTerms
    ) -> Self:
        """Every deterministic policy for ``channel`` (stage 4): RN-02, RN-03, RN-04
        and R02-S2, with the title format only where the channel has one (R01)."""
        policies = cls.for_channel(channel, channel_rules).with_lengths()
        if channel_rules.channels[channel].title_format is not None:
            policies = policies.with_title_format()
        return (
            policies.with_blocked_terms(blocked_terms)
            .with_number_fidelity()
            .with_material_fidelity()
            .with_cited_attributes()
            .with_nbcal()
        )

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.policies)

    def _with(self, name: str, policy: Policy) -> Self:
        if name in self.names:
            raise DomainError(f"policy {name!r} is already in the set")
        return replace(self, policies=(*self.policies, (name, policy)))

    def with_lengths(self) -> Self:
        """RN-03: channel limits and meta tags."""
        return self._with("lengths", check_lengths(self.channel_rules))

    def with_title_format(self) -> Self:
        """RN-03: title format of the channel (R01); fails if the channel has none."""
        fmt = self.channel_rules.channels[self.channel].title_format
        if fmt is None:
            raise DomainError(
                f"channel {self.channel.value!r} has no title_format in the channel rules"
            )
        return self._with("title_format", check_title_format(fmt))

    def with_blocked_terms(self, blocked_terms: BlockedTerms) -> Self:
        """RN-04: blocked terms, by category."""
        return self._with("blocked_terms", check_blocked_terms(blocked_terms))

    def with_number_fidelity(self) -> Self:
        """RN-02: every number and measure in the text exists in the source, in any unit."""
        return self._with("numbers_in_source", check_numbers_in_source)

    def with_material_fidelity(self) -> Self:
        """RN-02: every known material named in the text is in the product data."""
        return self._with("materials_in_source", check_materials_in_source)

    def with_cited_attributes(self) -> Self:
        """RN-02: every cited attribute exists and is used in the text (warning)."""
        return self._with("cited_attributes", check_cited_attributes)

    def with_nbcal(self) -> Self:
        """R02-S2: infantil_nbcal without promotion (error) nor similarity with
        breastfeeding (warning), and a reminder to check the Ministry of Health
        notice (warning)."""
        return self._with("nbcal", check_nbcal)

    def check(self, product: Product, draft: ContentDraft) -> ValidationReport:
        """Run every policy and build the report."""
        if not self.policies:
            raise DomainError(
                "empty PolicySet: start from PolicySet.standard_for() or add policies "
                "with with_lengths(), with_blocked_terms() or with_number_fidelity() "
                "before check()"
            )
        if draft.channel != self.channel:
            raise DomainError(
                f"draft for {draft.channel.value!r} checked with the "
                f"{self.channel.value!r} policies"
            )
        findings = [f for _, policy in self.policies for f in policy(product, draft)]
        return ValidationReport(sku=draft.sku, channel=draft.channel, findings=findings)
