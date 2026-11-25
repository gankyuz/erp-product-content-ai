"""ERP attribute names map to catalog keys; values are cleaned, not invented."""

from __future__ import annotations

import pytest

from erp_product_content_ai.config import CatalogConfig
from erp_product_content_ai.domain import AttributeValue, IssueSeverity, NormalizedAttribute
from erp_product_content_ai.normalization import IssueCode, map_attributes


def _attrs(raw: dict[str, AttributeValue | None], catalog: CatalogConfig) -> dict[str, object]:
    readings, _ = map_attributes(raw, catalog)
    return {r.attribute.key: r.attribute.value for r in readings}


@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("Marca", "brand"),
        ("marca", "brand"),
        ("  MARCA ", "brand"),
        ("Faixa  etária", "age_range"),
        ("EAN", "gtin"),
        ("Código de barras", "gtin"),
        ("Instruções de lavagem", "care_instructions"),
        ("Registro Anvisa", "anvisa_registration"),
        ("Selo Inmetro", "inmetro_registration"),
    ],
)
def test_erp_labels_map_to_catalog_keys(catalog: CatalogConfig, label: str, key: str) -> None:
    assert _attrs({label: "x"}, catalog) == {key: "x"}


def test_text_values_are_trimmed_and_keep_their_case(catalog: CatalogConfig) -> None:
    assert _attrs({"Marca": "  Casa   Aurora "}, catalog) == {"brand": "Casa Aurora"}


def test_numbers_in_text_attributes_become_text(catalog: CatalogConfig) -> None:
    attrs = _attrs({"GTIN": 7891234567895, "Modelo": 2024.0}, catalog)
    assert attrs == {"gtin": "7891234567895", "model": "2024"}


@pytest.mark.parametrize("empty", [None, "", "   ", False])
def test_empty_values_are_dropped_without_issue(
    catalog: CatalogConfig, empty: AttributeValue | None
) -> None:
    readings, issues = map_attributes({"Marca": empty}, catalog)
    assert readings == []
    assert issues == []


def test_measures_are_converted_to_the_catalog_unit(catalog: CatalogConfig) -> None:
    readings, issues = map_attributes(
        {"Largura": "50mm", "Peso": "1,2 kg", "Capacidade": "1 L"}, catalog
    )
    assert issues == []
    assert [r.attribute for r in readings] == [
        NormalizedAttribute(key="width", value=5, unit="cm"),
        NormalizedAttribute(key="weight", value=1200, unit="g"),
        NormalizedAttribute(key="capacity", value=1000, unit="ml"),
    ]


def test_unit_in_the_erp_label_reads_bare_numbers(catalog: CatalogConfig) -> None:
    readings, issues = map_attributes(
        {"Conteúdo líquido (ml)": "350", "Conteúdo líquido (g)": 200}, catalog
    )
    assert issues == []
    assert [r.attribute for r in readings] == [
        NormalizedAttribute(key="net_volume", value=350, unit="ml"),
        NormalizedAttribute(key="net_weight", value=200, unit="g"),
    ]


def test_unknown_attribute_is_a_warning_and_is_not_passed_on(catalog: CatalogConfig) -> None:
    readings, issues = map_attributes({"Voltagem": "220V", "Marca": "Aurora"}, catalog)
    assert [r.attribute.key for r in readings] == ["brand"]
    assert len(issues) == 1
    assert issues[0].code == IssueCode.UNKNOWN_ATTRIBUTE
    assert issues[0].field == "Voltagem"
    assert issues[0].severity == IssueSeverity.WARNING


@pytest.mark.parametrize("value", ["50", "5 kg", "1.200 g", "10 x 20 cm", True])
def test_unreadable_measure_is_unit_unknown_and_dropped(
    catalog: CatalogConfig, value: AttributeValue
) -> None:
    readings, issues = map_attributes({"Altura": value}, catalog)
    assert readings == []
    assert [(i.code, i.field, i.severity) for i in issues] == [
        (IssueCode.UNIT_UNKNOWN, "height", IssueSeverity.WARNING)
    ]


def test_true_in_a_text_attribute_is_invalid_value(catalog: CatalogConfig) -> None:
    readings, issues = map_attributes({"Selo Inmetro": True}, catalog)
    assert readings == []
    assert [(i.code, i.field) for i in issues] == [
        (IssueCode.INVALID_VALUE, "inmetro_registration")
    ]
