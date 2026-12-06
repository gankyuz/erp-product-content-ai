"""RN-02 completed in T06: units, materials and cited_attributes."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import FindingSeverity
from erp_product_content_ai.domain.content.policies import (
    check_cited_attributes,
    check_materials_in_source,
    check_numbers_in_source,
)
from tests.builders import a_draft, a_product


def _mug() -> Product:
    return (
        a_product()
        .without_attributes()
        .with_attribute("brand", "Aurora")
        .with_attribute("model", "C1")
        .with_attribute("material", "cerâmica")
        .with_attribute("capacity", 350, "ml")
        .build()
    )


def _bottle() -> Product:
    return (
        a_product()
        .named("Garrafa Aurora")
        .without_attributes()
        .with_attribute("material", "aço inoxidável")
        .with_attribute("net_weight", 1200, "g")
        .with_attribute("height", 25, "cm")
        .build()
    )


def _numbers(product: Product, text: str) -> list[str]:
    draft = a_draft().for_product(product).with_extra_text(text).build()
    return [f.evidence or "" for f in check_numbers_in_source(product, draft)]


# --- numbers and units -------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Comporta 0,35 litro.",
        "Comporta 0.35 l.",
        "São 350ml.",
        "Capacidade de 350 mililitros.",
    ],
)
def test_rn02_same_measure_in_another_unit_is_accepted(text: str) -> None:
    assert _numbers(_mug(), text) == []


@pytest.mark.parametrize(
    ("text", "evidence"),
    [
        ("Pesa 1,2 kg e tem 0,25 m de altura.", []),
        ("Pesa 1200 gramas e tem 250 mm.", []),
        ("Pesa 1,5 kg.", ["1,5 kg"]),
        ("Tem 30 cm de altura.", ["30 cm"]),
    ],
)
def test_rn02_mass_and_length_conversions(text: str, evidence: list[str]) -> None:
    assert _numbers(_bottle(), text) == evidence


def test_rn02_same_number_in_a_wrong_unit_is_an_error() -> None:
    # 350 is a source number, but 350 litres is not the 350 ml capacity.
    assert _numbers(_mug(), "Cabem 350 litros.") == ["350 litros"]


def test_rn02_number_that_is_nowhere_in_the_source_is_an_error() -> None:
    assert _numbers(_mug(), "Aguenta até 90 graus.") == ["90"]


def test_rn02_measure_of_a_kind_the_source_lacks_falls_back_to_numbers() -> None:
    # No length attribute: "350 mm" is judged by the plain number, as before T06.
    assert _numbers(_mug(), "Mede 350 mm.") == []
    assert _numbers(_mug(), "Mede 12 cm.") == ["12 cm"]


def test_rn02_measure_written_in_a_text_attribute_counts_as_source() -> None:
    supplement = (
        a_product()
        .named("Albumina Atleta")
        .without_attributes()
        .with_attribute("net_weight", 900, "g")
        .with_attribute("composition", "30 g de proteína por porção")
        .build()
    )
    assert _numbers(supplement, "Cada porção tem 30 g de proteína; embalagem de 0,9 kg.") == []


# --- materials ------------------------------------------------------------------------


def _materials(product: Product, text: str) -> list[str]:
    draft = a_draft().for_product(product).with_extra_text(text).build()
    findings = check_materials_in_source(product, draft)
    assert all(f.severity == FindingSeverity.ERROR and f.rule == "RN-02" for f in findings)
    return [f.evidence or "" for f in findings]


def test_rn02_material_not_in_the_source_is_an_error() -> None:
    assert _materials(_mug(), "Feita em Porcelana.") == ["Porcelana"]
    assert _materials(_mug(), "Com tampa de silicone.") == ["silicone"]


def test_rn02_material_in_the_source_is_accepted_ignoring_accents() -> None:
    assert _materials(_mug(), "Caneca de ceramica.") == []
    assert _materials(_bottle(), "Garrafa de aço inox.") == []


def test_rn02_general_material_word_for_a_specific_source_material() -> None:
    porcelain = a_product().without_attributes().with_attribute("material", "porcelana").build()
    assert _materials(porcelain, "Peça de cerâmica.") == []
    pp = a_product().without_attributes().with_attribute("material", "polipropileno").build()
    assert _materials(pp, "Corpo de plástico.") == []


def test_rn02_material_named_in_the_product_name_counts_as_source() -> None:
    product = a_product().named("Camiseta de algodão").without_attributes().build()
    assert _materials(product, "Camiseta de algodão.") == []


@pytest.mark.parametrize("text", ["Está lá na cozinha.", "Cobre a xícara.", "Ferro de passar."])
def test_rn02_words_left_out_of_the_material_list_are_never_flagged(text: str) -> None:
    assert _materials(_mug(), text) == []


def test_rn02_composition_counts_as_source_for_materials() -> None:
    shirt = (
        a_product()
        .without_attributes()
        .with_attribute("composition", "50% algodão e 50% poliéster")
        .build()
    )
    assert _materials(shirt, "Tecido de algodão e poliéster.") == []
    assert _materials(shirt, "Tecido de linho.") == ["linho"]


# --- cited_attributes -------------------------------------------------------------------


def _cited(product: Product, text: str, cited: list[str]) -> list[tuple[str, str]]:
    draft = (
        a_draft()
        .for_product(product)
        .build()
        .model_copy(
            update={
                "title": "Caneca",
                "short_description": "",
                "long_description": text,
                "bullets": [],
                "meta_title": "",
                "meta_description": "",
                "cited_attributes": cited,
            }
        )
    )
    findings = check_cited_attributes(product, draft)
    assert all(f.severity == FindingSeverity.WARNING and f.rule == "RN-02" for f in findings)
    return [(f.evidence or "", f.message) for f in findings]


def test_rn02_cited_attribute_not_used_in_the_text_is_a_warning() -> None:
    [(key, message)] = _cited(
        _mug(), "Caneca Aurora com 350 ml.", ["brand", "capacity", "material"]
    )
    assert key == "material"
    assert "not used" in message


def test_rn02_cited_attribute_the_product_does_not_have_is_a_warning() -> None:
    [(key, message)] = _cited(_mug(), "Caneca Aurora.", ["brand", "color"])
    assert key == "color"
    assert "not in the product" in message


def test_rn02_cited_measure_in_another_unit_counts_as_used() -> None:
    assert _cited(_mug(), "Comporta 0,35 litro.", ["capacity"]) == []


def test_rn02_attribute_used_but_not_cited_is_not_a_finding() -> None:
    assert _cited(_mug(), "Caneca Aurora de cerâmica com 350 ml.", ["brand"]) == []


def test_rn02_cited_text_attribute_matches_ignoring_accents_and_function_words() -> None:
    product = (
        a_product()
        .without_attributes()
        .with_attribute("age_range", "A partir de 6 meses")
        .with_attribute("composition", "50% algodão e 50% poliéster")
        .build()
    )
    text = "Indicada desde os 6 meses. Tecido com algodao."
    assert _cited(product, text, ["age_range", "composition"]) == []
