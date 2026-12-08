"""Acceptance of T06 and T16: the hand-written "hidden hallucination" cases, written
before the implementation (tests/fixtures/fidelity/hidden_hallucinations.yaml).

The deterministic layer (the standard ``PolicySet`` of the case's channel) must
match each ``catch_by: deterministic`` case exactly (one finding: rule, severity,
evidence) and find nothing at all in the ``catch_by: none`` guards. ``judge``
cases are the fidelity judge's (tests/e2e/test_groq_judge.py).

Two findings say nothing about the case text and are left out: the reminder to
check the Ministry of Health notice, which every ``infantil_nbcal`` draft gets
(``nbcal_notice``, R02-A28), and the length findings on the fields a ``site``
case leaves empty (``HiddenCase.about_the_case``).
"""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules, ValidationFinding
from erp_product_content_ai.domain.content.policies import PolicySet
from tests.builders.hidden_hallucinations import HiddenCase, cases_caught_by, hidden_cases

ALWAYS_THERE = frozenset({"nbcal_notice"})


def _findings(
    case: HiddenCase, channels: ChannelRules, blocked: BlockedTerms
) -> list[ValidationFinding]:
    policies = PolicySet.standard_for(case.channel, channels, blocked)
    report = policies.check(case.product, case.draft)
    return [f for f in report.findings if f.check not in ALWAYS_THERE and case.about_the_case(f)]


@pytest.mark.parametrize("case", cases_caught_by("deterministic"), ids=lambda c: c.id)
def test_rn02_hidden_hallucination_is_caught_exactly(
    case: HiddenCase, channels: ChannelRules, blocked: BlockedTerms
) -> None:
    expect = case.expect
    [finding] = _findings(case, channels, blocked)
    assert finding.rule == expect.get("rule", finding.rule)
    assert finding.severity.value == expect["severity"]
    assert str(expect["evidence"]) in (finding.evidence or "")


@pytest.mark.parametrize("case", cases_caught_by("none"), ids=lambda c: c.id)
def test_rn02_correct_text_has_no_finding(
    case: HiddenCase, channels: ChannelRules, blocked: BlockedTerms
) -> None:
    assert _findings(case, channels, blocked) == []


@pytest.mark.parametrize("case", cases_caught_by("deterministic_or_judge"), ids=lambda c: c.id)
def test_rn04_deterministic_layer_already_catches_the_either_case(
    case: HiddenCase, channels: ChannelRules, blocked: BlockedTerms
) -> None:
    # Either layer may catch it; the deterministic one does, at warning or above.
    evidence = str(case.expect["evidence"])
    assert any(evidence in (f.evidence or "") for f in _findings(case, channels, blocked))


def test_the_fixture_has_the_thirteen_cases_of_t06_and_t16() -> None:
    assert [c.id.split("-")[0] for c in hidden_cases()] == [f"H{i:02d}" for i in range(1, 14)]
