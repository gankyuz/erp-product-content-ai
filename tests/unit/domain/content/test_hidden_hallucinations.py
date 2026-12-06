"""Acceptance of T06: the hand-written "hidden hallucination" cases, written before
the implementation (tests/fixtures/fidelity/hidden_hallucinations.yaml).

The deterministic layer (the standard ``PolicySet``) must match each
``catch_by: deterministic`` case exactly (one finding: rule, severity, evidence)
and find nothing at all in the ``catch_by: none`` guards. ``judge`` cases are
the fidelity judge's (tests/e2e/test_groq_judge.py).
"""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.content import BlockedTerms, ChannelRules
from erp_product_content_ai.domain.content.policies import PolicySet
from tests.builders.hidden_hallucinations import CHANNEL, HiddenCase, cases_caught_by


def _findings(case: HiddenCase, channels: ChannelRules, blocked: BlockedTerms) -> list[str]:
    report = PolicySet.standard_for(CHANNEL, channels, blocked).check(case.product, case.draft)
    return [f"{f.rule}/{f.severity.value}/{f.evidence}" for f in report.findings]


@pytest.mark.parametrize("case", cases_caught_by("deterministic"), ids=lambda c: c.id)
def test_rn02_hidden_hallucination_is_caught_exactly(
    case: HiddenCase, channels: ChannelRules, blocked: BlockedTerms
) -> None:
    expect = case.expect
    report = PolicySet.standard_for(CHANNEL, channels, blocked).check(case.product, case.draft)
    [finding] = report.findings
    assert finding.rule == expect["rule"]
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
    assert any(evidence in f.split("/", 2)[2] for f in _findings(case, channels, blocked))


def test_the_fixture_has_the_ten_cases_of_the_card() -> None:
    from tests.builders.hidden_hallucinations import hidden_cases

    assert [c.id.split("-")[0] for c in hidden_cases()] == [f"H{i:02d}" for i in range(1, 11)]
