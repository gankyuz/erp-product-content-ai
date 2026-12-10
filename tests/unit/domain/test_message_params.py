"""Findings, data issues and routing reasons carry a code and the values behind it (ADR 0010).

The interfaces word every message from ``message_code`` and ``params``; the
English ``message`` stays for logs. These tests check that every code the
domain declares is reachable and that the values a screen needs are there.
"""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import (
    ISSUE_MESSAGE_CODES,
    AttributeKind,
    UnitError,
    UnitErrorReason,
    to_canonical,
)
from erp_product_content_ai.domain.content import FINDING_MESSAGE_CODES
from tests.builders.messages import every_finding, every_issue


def _by_code(items: list) -> dict:  # type: ignore[type-arg]
    out: dict = {}  # type: ignore[type-arg]
    for item in items:
        out.setdefault(item.message_code, item)
    return out


def test_every_finding_code_is_emitted_and_declared() -> None:
    codes = {f.message_code for f in every_finding()}
    assert codes == FINDING_MESSAGE_CODES


def test_every_issue_code_is_emitted_and_declared() -> None:
    codes = {i.message_code for i in every_issue()}
    assert codes == ISSUE_MESSAGE_CODES


def test_rn03_length_finding_carries_size_limit_and_channel() -> None:
    findings = [f for f in every_finding() if f.message_code == "lengths.over_limit"]
    title = next(f for f in findings if f.field == "title")
    assert title.params["field"] == "title"
    assert title.params["channel"] == "site"
    assert int(title.params["size"]) > int(title.params["max"])
    bullets = next(f for f in findings if f.field == "bullets")
    assert (bullets.params["size"], bullets.params["max"]) == (6, 5)


def test_rn04_blocked_term_carries_term_reason_and_source() -> None:
    found = _by_code(every_finding())["blocked_terms"]
    assert found.params["term"] == "100% seguro"
    assert "CDC art. 38" in found.params["reason"]
    assert "P3" in found.params["source"]


def test_rn02_invented_quantity_and_material_are_in_the_params() -> None:
    findings = every_finding()
    by_code = _by_code(findings)
    numbers = [f.params for f in findings if f.check == "numbers_in_source"]
    assert {"quantity": "500 ml"} in numbers
    assert by_code["materials_in_source"].params == {"material": "vidro"}
    assert by_code["cited_attributes.not_in_product"].params["attribute"] == "age_range"


def test_judge_reason_is_kept_without_the_english_prefix() -> None:
    found = _by_code(every_finding())["fidelity_judge"]
    assert found.params == {"reason": "nenhum atributo fala em isolamento térmico"}
    assert found.message.startswith("claim without basis")  # English stays for logs


def test_rn01_missing_attribute_carries_level_and_attribute() -> None:
    by_code = _by_code(every_issue())
    required = by_code["missing_attribute.required"]
    assert required.params == {"case": "required", "attribute": "brand", "causes": ""}
    assert by_code["missing_attribute.recommended"].params["attribute"] == "material"


def test_unit_issue_says_why_the_value_could_not_be_read() -> None:
    found = _by_code(every_issue())["unit_unknown"]
    assert found.params == {
        "label": "Largura",
        "attribute": "width",
        "reason": "wrong_unit",
        "value": "2 pol",
    }


def test_out_of_order_measures_carry_both_values() -> None:
    found = _by_code(every_issue())["contradictory_attribute.out_of_order"]
    assert found.params["smaller"] == "net_weight"
    assert (found.params["smaller_value"], found.params["larger_value"]) == (500, 300)
    assert found.params["unit"] == "g"


def test_unit_error_has_a_reason_code() -> None:
    for raw, kind, unit, reason in [
        ("50", AttributeKind.MASS, "g", UnitErrorReason.NO_UNIT),
        ("1.200 g", AttributeKind.MASS, "g", UnitErrorReason.AMBIGUOUS_SEPARATOR),
        ("10 x 20 cm", AttributeKind.LENGTH, "cm", UnitErrorReason.NOT_A_MEASURE),
        ("5 kg", AttributeKind.LENGTH, "cm", UnitErrorReason.WRONG_UNIT),
    ]:
        try:
            to_canonical(raw, kind, unit)
        except UnitError as exc:
            assert exc.reason == reason, raw
        else:
            raise AssertionError(f"{raw!r} should not be read")
