"""Contradictory values are reported and dropped; the code never picks one."""

from __future__ import annotations

from erp_product_content_ai.domain.catalog import (
    Attribute,
    AttributeValue,
    CatalogRules,
    IssueCode,
    IssueSeverity,
)
from erp_product_content_ai.domain.catalog.normalization import (
    check_ordered_measures,
    map_attributes,
    merge_readings,
)


def _merge(
    raw: dict[str, AttributeValue | None], catalog: CatalogRules
) -> tuple[list[Attribute], list[tuple[str, str | None]]]:
    readings, _ = map_attributes(raw, catalog)
    attributes, issues = merge_readings(readings)
    return attributes, [(i.code, i.field) for i in issues]


def test_same_attribute_with_different_values_is_contradictory(catalog: CatalogRules) -> None:
    attributes, issues = _merge({"GTIN": "7891234567895", "EAN": "7890000000001"}, catalog)
    assert attributes == []
    assert issues == [(IssueCode.CONTRADICTORY_ATTRIBUTE, "gtin")]


def test_case_variants_of_a_name_with_different_values_are_contradictory(
    catalog: CatalogRules,
) -> None:
    attributes, issues = _merge({"Cor": "Azul", "cor ": "Vermelho"}, catalog)
    assert attributes == []
    assert issues == [(IssueCode.CONTRADICTORY_ATTRIBUTE, "color")]


def test_measures_are_compared_after_conversion(catalog: CatalogRules) -> None:
    attributes, issues = _merge({"Largura": "50mm", "largura": "5 cm"}, catalog)
    assert attributes == [Attribute(key="width", value=5, unit="cm")]
    assert issues == []

    attributes, issues = _merge({"Largura": "50mm", "largura": "7 cm"}, catalog)
    assert attributes == []
    assert issues == [(IssueCode.CONTRADICTORY_ATTRIBUTE, "width")]


def test_repeated_text_differing_only_in_case_or_spaces_is_not_contradictory(
    catalog: CatalogRules,
) -> None:
    attributes, issues = _merge({"Cor": "Azul marinho", "cor": "azul  MARINHO"}, catalog)
    assert attributes == [Attribute(key="color", value="Azul marinho")]
    assert issues == []


def test_net_weight_above_weight_is_contradictory() -> None:
    attributes = [
        Attribute(key="net_weight", value=600, unit="g"),
        Attribute(key="weight", value=500, unit="g"),
        Attribute(key="brand", value="Aurora"),
    ]
    kept, issues = check_ordered_measures(attributes)
    assert [a.key for a in kept] == ["brand"]
    assert {(i.code, i.field) for i in issues} == {
        (IssueCode.CONTRADICTORY_ATTRIBUTE, "net_weight"),
        (IssueCode.CONTRADICTORY_ATTRIBUTE, "weight"),
    }
    assert all(i.severity == IssueSeverity.WARNING for i in issues)


def test_net_volume_above_capacity_is_contradictory() -> None:
    attributes = [
        Attribute(key="net_volume", value=500, unit="ml"),
        Attribute(key="capacity", value=350, unit="ml"),
    ]
    kept, issues = check_ordered_measures(attributes)
    assert kept == []
    assert len(issues) == 2


def test_net_content_equal_to_or_below_the_total_is_fine() -> None:
    attributes = [
        Attribute(key="net_weight", value=500, unit="g"),
        Attribute(key="weight", value=500, unit="g"),
        Attribute(key="net_volume", value=300, unit="ml"),
        Attribute(key="capacity", value=350, unit="ml"),
    ]
    assert check_ordered_measures(attributes) == (attributes, [])
