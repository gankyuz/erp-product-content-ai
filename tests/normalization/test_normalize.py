"""normalize(): RawProduct from the ERP -> NormalizedProduct ready (or not) for generation."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from erp_product_content_ai.config import CatalogConfig
from erp_product_content_ai.domain import (
    DataIssue,
    IssueSeverity,
    NormalizedAttribute,
    RawProduct,
)
from erp_product_content_ai.normalization import IssueCode, normalize

MakeRaw = Callable[..., RawProduct]  # fixture make_raw (conftest.py)


def _codes(issues: list[DataIssue]) -> set[tuple[str, str | None, IssueSeverity]]:
    return {(i.code, i.field, i.severity) for i in issues}


def _blocking(issues: list[DataIssue]) -> set[str | None]:
    return {i.field for i in issues if i.severity == IssueSeverity.BLOCKING}


def test_complete_kitchen_product_is_ready(catalog: CatalogConfig, make_raw: MakeRaw) -> None:
    product = make_raw(
        "Casa e cozinha",
        {
            "Marca": "Aurora",
            "Modelo": "Clássica",
            "Material": "Cerâmica",
            "Capacidade": "350ml",
            "Altura": "0,1 m",
        },
        sku=" CAN-001 ",
        name="Caneca  de cerâmica Aurora",
    )
    result = normalize(product, catalog)
    assert result.ready_for_generation
    assert result.issues == []
    assert result.category == "cozinha"
    assert result.sku == "CAN-001"
    assert result.name == "Caneca de cerâmica Aurora"
    assert result.attribute("capacity") == NormalizedAttribute(key="capacity", value=350, unit="ml")
    assert result.attribute("height") == NormalizedAttribute(key="height", value=10, unit="cm")


def test_category_given_as_key_is_kept(catalog: CatalogConfig, make_raw: MakeRaw) -> None:
    result = normalize(make_raw("cozinha", {"Marca": "A", "Modelo": "B"}), catalog)
    assert result.category == "cozinha"


def test_normalize_does_not_change_the_raw_product(
    catalog: CatalogConfig, make_raw: MakeRaw
) -> None:
    product = make_raw("Moda", {"Marca": " Aurora "})
    before = product.model_copy(deep=True)
    normalize(product, catalog)
    assert product == before


# --- RN-01: insufficient data does not generate text


def test_rn01_missing_required_attribute_blocks(catalog: CatalogConfig, make_raw: MakeRaw) -> None:
    result = normalize(make_raw("Casa e cozinha", {"Marca": "Aurora"}), catalog)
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
    catalog: CatalogConfig, make_raw: MakeRaw, category: str, required: set[str]
) -> None:
    result = normalize(make_raw(category, {}), catalog)
    assert _blocking(result.issues) == required


@pytest.mark.parametrize("empty", [None, "", "  ", False])
def test_rn01_empty_required_value_counts_as_missing(
    catalog: CatalogConfig, make_raw: MakeRaw, empty: object
) -> None:
    result = normalize(make_raw("Perfumaria", {"Marca": empty}), catalog)
    assert not result.ready_for_generation
    assert _blocking(result.issues) == {"brand"}


def test_rn01_unknown_category_still_requires_default_attributes(
    catalog: CatalogConfig, make_raw: MakeRaw
) -> None:
    result = normalize(make_raw("Eletrônicos", {}), catalog)
    assert not result.ready_for_generation
    assert result.category == "Eletrônicos"
    assert _codes(result.issues) == {
        (IssueCode.UNKNOWN_CATEGORY, "category", IssueSeverity.WARNING),
        (IssueCode.MISSING_ATTRIBUTE, "brand", IssueSeverity.BLOCKING),
    }


def test_rn01_contradictory_required_attribute_blocks(
    catalog: CatalogConfig, make_raw: MakeRaw
) -> None:
    product = make_raw(
        "Moda",
        {"Marca": "Aurora", "Gênero": "Feminino", "Tamanho": "P", "Cor": "Azul", "cor": "Rosa"},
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
    product = RawProduct(
        source_id=1,
        sku="CAN-002",
        name="Caneca",
        category="cozinha",
        price=10,
        attributes={"Marca": "Aurora", "Material": "Vidro", "Capacidade": "1.500 ml"},
    )
    result = normalize(product, strict)
    assert not result.ready_for_generation
    assert _codes(result.issues) == {
        (IssueCode.UNIT_UNKNOWN, "capacity", IssueSeverity.WARNING),
        (IssueCode.MISSING_ATTRIBUTE, "capacity", IssueSeverity.BLOCKING),
    }


def test_rn01_only_blocking_issues_stop_generation(
    catalog: CatalogConfig, make_raw: MakeRaw
) -> None:
    product = make_raw(
        "Moda",
        {
            "Marca": "Aurora",
            "Gênero": "Masculino",
            "Tamanho": "M",
            "Cor": "Preto",
            "Voltagem": "220V",  # unknown_attribute
            "Largura": "50",  # unit_unknown
        },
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


def test_missing_recommended_attribute_is_a_warning(
    catalog: CatalogConfig, make_raw: MakeRaw
) -> None:
    result = normalize(make_raw("Casa e cozinha", {"Marca": "Aurora", "Modelo": "X"}), catalog)
    assert result.ready_for_generation
    assert _codes(result.issues) == {
        (IssueCode.MISSING_ATTRIBUTE, "material", IssueSeverity.WARNING)
    }


def test_contradictory_measures_are_dropped_without_blocking(
    catalog: CatalogConfig, make_raw: MakeRaw
) -> None:
    product = make_raw(
        "Alimentos",
        {
            "Marca": "Aurora",
            "Prazo de validade": "12 meses",
            "Peso líquido": "1,2 kg",
            "Peso": "1 kg",
        },
    )
    result = normalize(product, catalog)
    assert result.ready_for_generation
    assert result.attribute("net_weight") is None
    assert result.attribute("weight") is None
    assert {i.field for i in result.issues} == {"net_weight", "weight"}
