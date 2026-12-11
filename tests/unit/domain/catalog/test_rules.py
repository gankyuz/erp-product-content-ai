"""Catalog rules with product types and vocabularies (ADR 0011, A.1 and A.2; T18)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from erp_product_content_ai.domain.catalog import (
    Attribute,
    AttributeDef,
    AttributeKind,
    CatalogRules,
    CategoryDef,
    Product,
    ProductTypeDef,
    completeness,
    same_value,
)
from erp_product_content_ai.domain.catalog.normalization import check_completeness
from erp_product_content_ai.domain.shared import Sku

TEXT = AttributeKind.TEXT


def _rules() -> CatalogRules:
    text = {"kind": TEXT}
    return CatalogRules(
        default_required=["brand"],
        attributes={
            key: AttributeDef(labels=[key.capitalize()], **text)
            for key in ("brand", "product_type", "shelf_life", "roast_level", "grind", "floral")
        },
        categories={
            "alimentos": CategoryDef(
                label="Alimentos",
                required=["brand"],
                recommended=["product_type", "shelf_life"],
                product_types={
                    "cafe": ProductTypeDef(label="Café", recommended=["roast_level", "grind"]),
                    "mel": ProductTypeDef(label="Mel", recommended=["floral", "shelf_life"]),
                },
            ),
            "cozinha": CategoryDef(label="Casa e cozinha", required=["brand"]),
        },
    )


def _product(category: str, **attributes: str) -> Product:
    return Product(
        source_id=1,
        sku=Sku("ALI-1"),
        name="Produto",
        category=category,
        price=10.0,
        attributes=[Attribute(key=k, value=v) for k, v in attributes.items()],
    )


def test_type_recommended_attributes_add_to_the_category_without_repeats() -> None:
    rules = _rules()
    assert rules.recommended_for("alimentos") == ["product_type", "shelf_life"]
    assert rules.recommended_for("alimentos", "cafe") == [
        "product_type",
        "shelf_life",
        "roast_level",
        "grind",
    ]
    assert rules.recommended_for("alimentos", "mel") == ["product_type", "shelf_life", "floral"]
    assert rules.recommended_for("alimentos", "desconhecido") == ["product_type", "shelf_life"]
    expected = ["brand", "product_type", "shelf_life", "floral"]
    assert rules.expected_for("alimentos", "mel") == expected


def test_product_type_matches_key_or_label_ignoring_accents_and_case() -> None:
    rules = _rules()
    assert rules.product_type_key("alimentos", "Café") == "cafe"
    assert rules.product_type_key("alimentos", " CAFE ") == "cafe"
    assert rules.product_type_key("alimentos", "mel") == "mel"
    assert rules.product_type_key("alimentos", "Azeite") is None
    assert rules.product_type_key("cozinha", "Café") is None


def test_unknown_attribute_in_a_product_type_is_refused() -> None:
    with pytest.raises(ValidationError, match="unknown attributes"):
        CatalogRules(
            default_required=["brand"],
            attributes={"brand": AttributeDef(labels=["Marca"], kind=TEXT)},
            categories={
                "alimentos": CategoryDef(
                    label="Alimentos",
                    required=["brand"],
                    product_types={"cafe": ProductTypeDef(label="Café", recommended=["torra"])},
                )
            },
        )


def test_a_category_with_types_needs_the_product_type_attribute() -> None:
    with pytest.raises(ValidationError, match="product_type"):
        CatalogRules(
            default_required=["brand"],
            attributes={"brand": AttributeDef(labels=["Marca"], kind=TEXT)},
            categories={
                "alimentos": CategoryDef(
                    label="Alimentos", required=["brand"], product_types={"cafe": {"label": "Café"}}
                )
            },
        )


def test_vocabulary_only_on_text_attributes() -> None:
    assert AttributeDef(labels=["Torra"], kind=TEXT, values=["Clara", "Média"]).values
    with pytest.raises(ValidationError):
        AttributeDef(labels=["Peso"], kind=AttributeKind.MASS, unit="g", values=["100 g"])
    with pytest.raises(ValidationError):
        AttributeDef(labels=["Torra"], kind=TEXT, values=[])


@pytest.mark.parametrize(
    ("value", "expected", "same"),
    [
        ("Não contém glúten", "nao_contem_gluten", True),
        ("NAO CONTEM GLUTEN", "Não contém glúten", True),
        ("Contém glúten", "nao_contem_gluten", False),
        ("100% arábica", "100% arábica", True),
        ("Predominantemente arábica", "100% arábica", False),
        ("Leite, soja", "soja", True),
        ("Sim", "sim", True),
    ],
)
def test_same_value_ignores_accents_case_and_punctuation(
    value: str, expected: str, same: bool
) -> None:
    assert same_value(value, expected) is same


def test_completeness_counts_expected_attributes_of_category_and_type() -> None:
    rules = _rules()
    coffee = _product("alimentos", brand="Grão", product_type="Café", roast_level="Média")
    result = completeness(coffee, rules)
    assert result.expected == ("brand", "product_type", "shelf_life", "roast_level", "grind")
    assert result.filled == ("brand", "product_type", "roast_level")
    assert result.missing == ("shelf_life", "grind")
    assert result.ratio == pytest.approx(0.6)
    assert not result.is_low


def test_completeness_is_low_for_a_thin_record() -> None:
    thin = _product("alimentos", brand="Grão", product_type="Café")
    assert completeness(thin, _rules()).is_low


def test_completeness_without_a_known_type_uses_the_category() -> None:
    untyped = _product("alimentos", brand="Grão", shelf_life="12 meses")
    assert completeness(untyped, _rules()).expected == ("brand", "product_type", "shelf_life")


def test_completeness_of_an_unknown_category_uses_default_required() -> None:
    result = completeness(_product("Eletrônicos", brand="X"), _rules())
    assert (result.expected, result.ratio) == (("brand",), 1.0)


def test_rn01_type_recommended_attributes_are_warnings_never_blocking() -> None:
    coffee = _product("alimentos", brand="Grão", product_type="Café")
    issues = check_completeness(coffee.attributes, "alimentos", _rules())
    assert {(i.field, i.severity.value) for i in issues} == {
        ("shelf_life", "warning"),
        ("roast_level", "warning"),
        ("grind", "warning"),
    }
