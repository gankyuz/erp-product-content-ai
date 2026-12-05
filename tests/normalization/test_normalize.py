"""normalize(): RawProduct from the ERP -> NormalizedProduct ready (or not) for generation."""

from __future__ import annotations

import pytest

from erp_product_content_ai.config import CatalogConfig
from erp_product_content_ai.domain import (
    DataIssue,
    IssueSeverity,
    NormalizedAttribute,
)
from erp_product_content_ai.normalization import IssueCode, normalize
from tests.builders import a_raw_product


def _codes(issues: list[DataIssue]) -> set[tuple[str, str | None, IssueSeverity]]:
    return {(i.code, i.field, i.severity) for i in issues}


def _blocking(issues: list[DataIssue]) -> set[str | None]:
    return {i.field for i in issues if i.severity == IssueSeverity.BLOCKING}


def test_complete_kitchen_product_is_ready(catalog: CatalogConfig) -> None:
    product = (
        a_raw_product()
        .in_category("Casa e cozinha")
        .with_sku(" CAN-001 ")
        .named("Caneca  de cerâmica Aurora")
        .with_attribute("Capacidade", "350ml")
        .with_attribute("Altura", "0,1 m")
        .build()
    )
    result = normalize(product, catalog)
    assert result.ready_for_generation
    assert result.issues == []
    assert result.category == "cozinha"
    assert result.sku == "CAN-001"
    assert result.name == "Caneca de cerâmica Aurora"
    assert result.attribute("capacity") == NormalizedAttribute(key="capacity", value=350, unit="ml")
    assert result.attribute("height") == NormalizedAttribute(key="height", value=10, unit="cm")


def test_category_given_as_key_is_kept(catalog: CatalogConfig) -> None:
    result = normalize(a_raw_product().in_category("cozinha").build(), catalog)
    assert result.category == "cozinha"


def test_normalize_does_not_change_the_raw_product(catalog: CatalogConfig) -> None:
    product = a_raw_product().in_category("Moda").with_attribute("Marca", " Aurora ").build()
    before = product.model_copy(deep=True)
    normalize(product, catalog)
    assert product == before


# --- RN-01: insufficient data does not generate text


def test_rn01_missing_required_attribute_blocks(catalog: CatalogConfig) -> None:
    result = normalize(
        a_raw_product().in_category("Casa e cozinha").without("model").build(), catalog
    )
    assert not result.ready_for_generation
    assert (IssueCode.MISSING_ATTRIBUTE, "model", IssueSeverity.BLOCKING) in _codes(result.issues)


@pytest.mark.parametrize(
    ("category", "required"),
    [
        ("Casa e cozinha", {"brand", "model"}),
        ("Moda", {"brand", "gender", "size", "color"}),
        ("Suplementos alimentares", {"brand", "gtin", "anvisa_registration"}),
        ("Brinquedos", {"brand", "inmetro_registration"}),
        ("Perfumaria", {"brand"}),
    ],
)
def test_rn01_required_attributes_come_from_the_catalog(
    catalog: CatalogConfig, category: str, required: set[str]
) -> None:
    result = normalize(a_raw_product().in_category(category).without_attributes().build(), catalog)
    assert _blocking(result.issues) == required


@pytest.mark.parametrize("empty", [None, "", "  ", False])
def test_rn01_empty_required_value_counts_as_missing(catalog: CatalogConfig, empty: object) -> None:
    result = normalize(
        a_raw_product().in_category("Perfumaria").with_attribute("Marca", empty).build(), catalog
    )
    assert not result.ready_for_generation
    assert _blocking(result.issues) == {"brand"}


def test_rn01_unknown_category_still_requires_default_attributes(catalog: CatalogConfig) -> None:
    result = normalize(
        a_raw_product().in_category("Eletrônicos").without_attributes().build(), catalog
    )
    assert not result.ready_for_generation
    assert result.category == "Eletrônicos"
    assert _codes(result.issues) == {
        (IssueCode.UNKNOWN_CATEGORY, "category", IssueSeverity.WARNING),
        (IssueCode.MISSING_ATTRIBUTE, "brand", IssueSeverity.BLOCKING),
    }


def test_rn01_contradictory_required_attribute_blocks(catalog: CatalogConfig) -> None:
    product = (
        a_raw_product()
        .in_category("Moda")
        .without_attributes()
        .with_attributes(
            {"Marca": "Aurora", "Gênero": "Feminino", "Tamanho": "P", "Cor": "Azul", "cor": "Rosa"}
        )
        .build()
    )
    result = normalize(product, catalog)
    assert not result.ready_for_generation
    assert result.attribute("color") is None
    assert _blocking(result.issues) == {"color"}
    missing = next(i for i in result.issues if i.code == IssueCode.MISSING_ATTRIBUTE)
    assert "contradictory_attribute" in missing.message


def test_rn01_unreadable_required_value_blocks(catalog: CatalogConfig) -> None:
    # No measure is required in config/catalog.yaml today; the rule is generic.
    strict = catalog.model_copy(
        update={
            "categories": {
                **catalog.categories,
                "cozinha": catalog.categories["cozinha"].model_copy(
                    update={"required": ["brand", "capacity"]}
                ),
            }
        }
    )
    product = (
        a_raw_product()
        .in_category("cozinha")
        .with_sku("CAN-002")
        .without("model")
        .with_attribute("Material", "Vidro")
        .with_attribute("Capacidade", "1.500 ml")
        .build()
    )
    result = normalize(product, strict)
    assert not result.ready_for_generation
    assert _codes(result.issues) == {
        (IssueCode.UNIT_UNKNOWN, "capacity", IssueSeverity.WARNING),
        (IssueCode.MISSING_ATTRIBUTE, "capacity", IssueSeverity.BLOCKING),
    }


def test_rn01_only_blocking_issues_stop_generation(catalog: CatalogConfig) -> None:
    product = (
        a_raw_product()
        .in_category("Moda")
        .without("material")
        .without("composition")
        .with_attribute("Voltagem", "220V")  # unknown_attribute
        .with_attribute("Largura", "50")  # unit_unknown
        .build()
    )
    result = normalize(product, catalog)
    assert result.ready_for_generation
    assert _codes(result.issues) == {
        (IssueCode.UNKNOWN_ATTRIBUTE, "Voltagem", IssueSeverity.WARNING),
        (IssueCode.UNIT_UNKNOWN, "width", IssueSeverity.WARNING),
        (IssueCode.MISSING_ATTRIBUTE, "material", IssueSeverity.WARNING),
        (IssueCode.MISSING_ATTRIBUTE, "composition", IssueSeverity.WARNING),
    }


# --- warnings that do not block


def test_missing_recommended_attribute_is_a_warning(catalog: CatalogConfig) -> None:
    result = normalize(
        a_raw_product().in_category("Casa e cozinha").without("material").build(), catalog
    )
    assert result.ready_for_generation
    assert _codes(result.issues) == {
        (IssueCode.MISSING_ATTRIBUTE, "material", IssueSeverity.WARNING)
    }


def test_contradictory_measures_are_dropped_without_blocking(catalog: CatalogConfig) -> None:
    product = (
        a_raw_product()
        .in_category("Alimentos")
        .with_attribute("Peso líquido", "1,2 kg")
        .with_attribute("Peso", "1 kg")
        .build()
    )
    result = normalize(product, catalog)
    assert result.ready_for_generation
    assert result.attribute("net_weight") is None
    assert result.attribute("weight") is None
    assert {i.field for i in result.issues} == {"net_weight", "weight"}
