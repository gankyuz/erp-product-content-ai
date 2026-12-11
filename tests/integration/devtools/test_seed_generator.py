"""Synthetic catalog (T02, T18): contract with config/catalog.yaml, determinism and dirt.

Two profiles: ``alimentos`` (café, mel and chocolate, the default since T18)
and ``multicategoria`` (the T02 catalog). Tests that hold for any catalog run
on both (``catalog`` fixture); the others name their profile.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("faker")

from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.domain.content.policies import blocked_terms_in
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_catalog_rules
from erp_product_content_ai.infrastructure.devtools.seed import (
    DIRT_TARGETS,
    ContradictionKind,
    DirtKind,
    SeedCatalog,
    SeedProduct,
    build_manifest,
    generate_catalog,
    write_manifest,
)

CONFIG = load_catalog_rules()
MEASURE = re.compile(r"^(\d+(?:[.,]\d+)?) ?(mm|cm|m|g|kg|ml|L)$")
TO_CANONICAL = {"mm": 0.1, "cm": 1, "m": 100, "g": 1, "kg": 1000, "ml": 1, "L": 1000}
AMBIGUOUS = re.compile(r"\d[.,]\d{3}(?!\d)")


@pytest.fixture(scope="module")
def food() -> SeedCatalog:
    return generate_catalog(CONFIG)


@pytest.fixture(scope="module")
def multi() -> SeedCatalog:
    return generate_catalog(CONFIG, profile="multicategoria")


@pytest.fixture(scope="module", params=["alimentos", "multicategoria"])
def catalog(request: pytest.FixtureRequest, food: SeedCatalog, multi: SeedCatalog) -> SeedCatalog:
    return food if request.param == "alimentos" else multi


def _attrs(p: SeedProduct) -> list[tuple[str, str, tuple[str, ...]]]:
    """(canonical key, label, values) for each attribute line."""
    out = []
    for line in p.template.attribute_lines:
        key = CONFIG.key_for_label(line.attribute)
        assert key is not None, line.attribute
        out.append((key, line.attribute, line.values))
    return out


def _amount(text: str) -> float:
    """Canonical amount of an unambiguous measure ("0,35 L" -> 350)."""
    match = MEASURE.match(text)
    assert match and not AMBIGUOUS.search(text), text
    return float(match.group(1).replace(",", ".")) * TO_CANONICAL[match.group(2)]


def _value(p: SeedProduct, key: str) -> str | None:
    return next((values[0] for k, _, values in _attrs(p) if k == key), None)


def _labels(p: SeedProduct, kind: DirtKind) -> list[str | None]:
    return [d.attribute for d in p.dirt if d.kind == kind]


# --- contract with config/catalog.yaml -------------------------------------


def test_food_catalog_is_only_coffee_honey_and_chocolate(food: SeedCatalog) -> None:
    assert (food.profile, len(food.products)) == ("alimentos", 120)
    assert {p.category for p in food.products} == {"alimentos"}
    types = Counter(_type(p) for p in food.products)
    assert set(types) == {"cafe", "mel", "chocolate"}
    assert min(types.values()) >= 25, types


def test_multi_category_catalog_has_every_category(multi: SeedCatalog) -> None:
    assert (multi.profile, len(multi.products)) == ("multicategoria", 300)
    assert {p.category for p in multi.products} == set(CONFIG.categories)


def test_category_names_are_catalog_labels(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        assert p.template.category == CONFIG.categories[p.category].label


def test_attribute_names_are_catalog_labels(catalog: SeedCatalog) -> None:
    labels = {lbl for attr in CONFIG.attributes.values() for lbl in attr.labels}
    used = {line.attribute for p in catalog.products for line in p.template.attribute_lines}
    assert used <= labels, used - labels
    assert {"EAN", "GTIN"} <= used  # alternative labels show up too


@pytest.mark.parametrize(
    ("profile", "products", "message"),
    [
        ("alimentos", 89, "between 90 and 150"),
        ("alimentos", 151, "between 90 and 150"),
        ("multicategoria", 199, "between 200 and 500"),
        ("multicategoria", 501, "between 200 and 500"),
    ],
)
def test_refuses_catalog_size_outside_the_profile_range(
    profile: str, products: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        generate_catalog(CONFIG, products=products, profile=profile)


def test_refuses_an_unknown_profile() -> None:
    with pytest.raises(ValueError, match="unknown seed profile"):
        generate_catalog(CONFIG, profile="moda")


def test_refuses_a_recommended_attribute_the_seed_cannot_fill() -> None:
    data = CONFIG.model_dump()
    data["categories"]["alimentos"]["product_types"]["cafe"]["recommended"].append("cocoa_origin")
    with pytest.raises(ValueError, match="cannot fill \\['cocoa_origin'\\]"):
        generate_catalog(CatalogRules.model_validate(data))


# --- determinism -------------------------------------------------------------


def test_same_seed_gives_same_catalog_and_manifest(catalog: SeedCatalog) -> None:
    again = generate_catalog(CONFIG, profile=catalog.profile)
    assert again == catalog
    assert build_manifest(again, CONFIG) == build_manifest(catalog, CONFIG)


def test_other_seed_gives_other_catalog(catalog: SeedCatalog) -> None:
    other = generate_catalog(CONFIG, seed=catalog.seed + 1, profile=catalog.profile)
    assert [p.template.name for p in other.products] != [p.template.name for p in catalog.products]


# --- Odoo shape (R04) --------------------------------------------------------------


def test_skus_and_names_are_unique(catalog: SeedCatalog) -> None:
    skus = [sku for p in catalog.products for sku in p.template.skus]
    assert len(skus) == len(set(skus))
    assert len({p.sku for p in catalog.products}) == len(catalog.products)
    names = [p.template.name for p in catalog.products]
    assert len(names) == len(set(names))


def test_only_color_and_size_create_variants(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        variant_attrs = {
            CONFIG.key_for_label(line.attribute)
            for line in p.template.attribute_lines
            if line.creates_variants
        }
        assert variant_attrs <= {"color", "size"}


def test_fashion_has_color_and_size_variants_with_sku_each(multi: SeedCatalog) -> None:
    catalog = multi
    fashion = [p for p in catalog.products if p.category == "moda"]
    assert fashion
    for p in fashion:
        assert len(p.template.variants) >= 4
        assert all(v.sku.startswith(f"{p.sku}-") for v in p.template.variants)
        assert {CONFIG.key_for_label(a) for v in p.template.variants for a in v.combination} == {
            "color",
            "size",
        }
    others = [p for p in catalog.products if p.category != "moda"]
    assert all(p.template.skus == [p.sku] for p in others)


def test_prices_look_like_retail_prices_in_reais(catalog: SeedCatalog) -> None:
    prices = [p.template.list_price for p in catalog.products]
    assert all(0 < price < 1000 and round(price % 1, 2) == 0.9 for price in prices)


def test_multi_category_prices_exercise_the_review_threshold(multi: SeedCatalog) -> None:
    assert any(p.template.list_price > 500 for p in multi.products)  # RN-05


def test_food_prices_grow_with_the_package(food: SeedCatalog) -> None:
    # A 1 kg pack of coffee or honey never costs less than the cheapest 250 g one.
    by_size: dict[tuple[str | None, str], list[float]] = {}
    for p in food.products:
        size = _value(p, "net_weight")
        if size in ("250 g", "1000 g") and not p.has(DirtKind.NEAR_DUPLICATE):
            by_size.setdefault((_type(p), size), []).append(p.template.list_price)
    for kind in ("cafe", "mel"):
        assert min(by_size[(kind, "1000 g")]) > min(by_size[(kind, "250 g")]), kind


def test_clean_descriptions_have_no_blocked_terms(catalog: SeedCatalog) -> None:
    blocked = load_blocked_terms()
    for p in catalog.products:
        text = p.template.description_sale or ""
        hits = [t.term for t in blocked_terms_in(blocked, text, p.category)]
        assert hits == [], (p.sku, hits)


# --- planted dirt: proportions -----------------------------------------------------


@pytest.mark.parametrize(
    ("profile", "products"),
    [
        ("alimentos", 90),
        ("alimentos", 120),
        ("alimentos", 150),
        ("multicategoria", 200),
        ("multicategoria", 300),
        ("multicategoria", 500),
    ],
)
def test_manifest_has_every_dirt_kind_in_the_requested_share(profile: str, products: int) -> None:
    catalog = generate_catalog(CONFIG, products=products, profile=profile)
    manifest = build_manifest(catalog, CONFIG)
    for kind, target in DIRT_TARGETS.items():
        entry = manifest["dirt"][kind.value]
        labeled = sum(1 for item in manifest["items"].values() if _has(item, kind))
        assert entry["products"] == labeled == round(products * target), kind


def _has(item: dict[str, object], kind: DirtKind) -> bool:
    dirt = item["dirt"]
    assert isinstance(dirt, list)
    return any(d["kind"] == kind.value for d in dirt)


def test_every_contradiction_subtype_is_planted(multi: SeedCatalog) -> None:
    subtypes = Counter(d.subtype for p in multi.products for d in p.dirt if d.subtype)
    assert set(subtypes) == set(ContradictionKind)
    assert max(subtypes.values()) - min(subtypes.values()) <= 1


def test_food_catalog_plants_the_contradictions_it_can_show(food: SeedCatalog) -> None:
    # No product of the niche is sold by volume, so net volume > capacity cannot appear.
    subtypes = Counter(d.subtype for p in food.products for d in p.dirt if d.subtype)
    assert set(subtypes) == {
        ContradictionKind.CONFLICTING_VALUES,
        ContradictionKind.NET_WEIGHT_ABOVE_WEIGHT,
    }
    assert max(subtypes.values()) - min(subtypes.values()) <= 1


# --- planted dirt: each label matches the data, and only labeled products are dirty ---


def test_missing_description_and_supplier_text(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        text = p.template.description_sale
        assert (text is None) == p.has(DirtKind.MISSING_DESCRIPTION)
        supplier = text is not None and text.isupper() and "FORNECEDOR:" in text
        assert supplier == p.has(DirtKind.SUPPLIER_TEXT), p.sku


def test_missing_required_attribute_only_where_labeled(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        present = {key for key, _, _ in _attrs(p)}
        missing = set(CONFIG.required_for(p.category)) - present
        assert missing == set(_labels(p, DirtKind.MISSING_REQUIRED_ATTRIBUTE)), p.sku


def test_conflicting_values_only_where_labeled(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        by_key: dict[str, list[str]] = {}
        for key, _, values in _attrs(p):
            by_key.setdefault(key, []).append(values[0])
        repeated = {k for k, vals in by_key.items() if len(vals) > 1}
        labeled = {d.attribute for d in p.dirt if d.subtype == ContradictionKind.CONFLICTING_VALUES}
        assert repeated == labeled, p.sku
        for key in repeated:
            first, second = by_key[key]
            if CONFIG.attributes[key].unit:  # measures differ after conversion
                assert _amount(first) != _amount(second)
            else:
                assert first != second


@pytest.mark.parametrize(
    ("net", "gross", "subtype"),
    [
        ("net_weight", "weight", ContradictionKind.NET_WEIGHT_ABOVE_WEIGHT),
        ("net_volume", "capacity", ContradictionKind.NET_VOLUME_ABOVE_CAPACITY),
    ],
)
def test_net_above_gross_only_where_labeled(
    multi: SeedCatalog, net: str, gross: str, subtype: ContradictionKind
) -> None:
    catalog = multi
    checked = 0
    for p in catalog.products:
        net_text, gross_text = _value(p, net), _value(p, gross)
        if net_text is None or gross_text is None or p.has(DirtKind.AMBIGUOUS_UNIT):
            continue
        checked += 1
        labeled = any(d.subtype == subtype for d in p.dirt)
        assert (_amount(net_text) > _amount(gross_text)) == labeled, p.sku
    assert checked > 20


def test_mixed_units_only_where_labeled(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        mixed = set()
        for key, _, values in _attrs(p):
            unit = CONFIG.attributes[key].unit
            match = MEASURE.match(values[0])
            if unit and match and match.group(2) != unit:
                mixed.add(key)
        assert mixed == set(_labels(p, DirtKind.MIXED_UNITS)), p.sku


def test_ambiguous_unit_only_where_labeled(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        ambiguous = {
            key
            for key, _, values in _attrs(p)
            if CONFIG.attributes[key].unit and AMBIGUOUS.search(values[0])
        }
        assert ambiguous == set(_labels(p, DirtKind.AMBIGUOUS_UNIT)), p.sku


def test_food_weights_are_written_in_several_ways(food: SeedCatalog) -> None:
    measures = [v for p in food.products for v in (_value(p, "net_weight"),) if v]
    for pattern in (r"^\d+ g$", r"^\d+g$", r"^\d+,\d+ ?kg$", r"^1\.000 g$"):
        assert any(re.match(pattern, m) for m in measures), pattern


def test_unit_spellings_from_the_card_appear(multi: SeedCatalog) -> None:
    # T02 card: "50mm", "5 cm", "0,05m", "1,2 kg", "350ml".
    catalog = multi
    measures = [
        v
        for p in catalog.products
        for key, _, values in _attrs(p)
        if CONFIG.attributes[key].unit
        for v in values
    ]
    patterns = [r"^\d+mm$", r"^\d+ cm$", r"^\d+,\d+m$", r"^\d+,\d+ kg$", r"^\d+ml$"]
    for pattern in patterns:
        assert any(re.match(pattern, m) for m in measures), pattern


def test_near_duplicates_point_to_a_clean_product_of_the_same_kind(catalog: SeedCatalog) -> None:
    by_sku = {p.sku: p for p in catalog.products}
    dups = [p for p in catalog.products if p.has(DirtKind.NEAR_DUPLICATE)]
    assert dups
    for dup in dups:
        (label,) = dup.dirt
        assert label.related_sku is not None
        original = by_sku[label.related_sku]
        assert original.dirt == ()
        assert original.category == dup.category
        assert original.template.name != dup.template.name
        assert _attrs(original) == _attrs(dup)
        squash = re.compile(r"\W+")
        assert set(squash.split(dup.template.name.lower())) & set(
            squash.split(original.template.name.lower())
        )


# --- manifest file -------------------------------------------------------------------


def test_manifest_file_lists_every_product_by_sku(multi: SeedCatalog, tmp_path: Path) -> None:
    catalog = multi
    path = tmp_path / "data" / "seed_manifest.json"
    write_manifest(catalog, CONFIG, path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest["profile"] == "multicategoria"
    assert set(manifest["items"]) == {p.sku for p in catalog.products}
    assert manifest["variants"] == sum(len(p.template.variants) for p in catalog.products)
    assert manifest["contradiction_subtypes"] == {
        "conflicting_values": 5,
        "net_weight_above_weight": 5,
        "net_volume_above_capacity": 5,
    }
    item = next(i for i in manifest["items"].values() if i["category"] == "moda")
    assert len(item["variant_skus"]) > 1


def test_food_manifest_counts_products_and_thin_records_per_type(food: SeedCatalog) -> None:
    manifest = build_manifest(food, CONFIG)
    assert (manifest["profile"], manifest["products"], manifest["variants"]) == (
        "alimentos",
        120,
        120,
    )
    per_type = manifest["product_types"]
    assert set(per_type) == {"cafe", "mel", "chocolate"}
    assert sum(t["products"] for t in per_type.values()) == 120
    thin = [sku for sku, item in manifest["items"].items() if item["thin_data"]]
    assert sum(t["thin"] for t in per_type.values()) == len(thin) == 42
    assert all(t["thin"] > 0 for t in per_type.values())


# --- T18: rich and thin records, vocabulary, coherent proofs --------------------------


def _type(p: SeedProduct) -> str | None:
    value = _value(p, "product_type")
    return CONFIG.product_type_key(p.category, value) if value else None


def test_thin_records_lack_exactly_the_labeled_recommended_attributes(
    catalog: SeedCatalog,
) -> None:
    for p in catalog.products:
        if p.has(DirtKind.CONTRADICTORY_ATTRIBUTES):
            continue  # a conflicting pair stays in the ERP; normalization drops it
        present = {key for key, _, _ in _attrs(p)}
        lacking = set(CONFIG.recommended_for(p.category, _type(p))) - present
        labeled = {k for d in p.dirt if d.kind == DirtKind.THIN_DATA for k in d.missing}
        assert lacking == labeled, p.sku


def test_rich_food_records_carry_optional_detail_and_thin_ones_do_not(food: SeedCatalog) -> None:
    expected_keys = {
        k for p in food.products for k in CONFIG.expected_for(p.category, _type(p))
    } | {"gtin", "weight"}
    extra = {
        p.sku: {k for k, _, _ in _attrs(p)} - expected_keys
        for p in food.products
        if not p.has(DirtKind.NEAR_DUPLICATE)
    }
    thin = {p.sku for p in food.products if p.has(DirtKind.THIN_DATA)}
    assert all(not extra[sku] for sku in thin if sku in extra)
    rich = [sku for sku in extra if sku not in thin]
    assert sum(len(extra[sku]) >= 5 for sku in rich) > len(rich) // 2


def test_food_values_come_from_the_catalog_vocabulary(food: SeedCatalog) -> None:
    for p in food.products:
        for key, _, values in _attrs(p):
            vocabulary = CONFIG.attributes[key].values
            if vocabulary is None:
                continue
            items = values[0].split(", ") if CONFIG.attributes[key].multiple else [values[0]]
            folded = {v.casefold() for v in vocabulary}
            assert all(i.casefold() in folded for i in items), (p.sku, key, values[0])


@pytest.mark.parametrize(
    ("key", "at_least"),
    [
        ("coffee_species", 3),
        ("roast_level", 3),
        ("grind", 3),
        ("processing_method", 4),
        ("origin_region", 8),
        ("sensory_notes", 10),
        ("floral_origin", 6),
        ("honey_presentation", 4),
        ("chocolate_type", 4),
        ("cocoa_percentage", 6),
        ("cocoa_origin", 4),
    ],
)
def test_food_catalog_varies_within_each_type(food: SeedCatalog, key: str, at_least: int) -> None:
    values = {_value(p, key) for p in food.products} - {None}
    assert len(values) >= at_least, (key, values)


def test_roast_point_matches_the_agtron_disc(food: SeedCatalog) -> None:
    # R09-A34 (Annex IV of Portaria 570): clara 75-95, média 55-65, escura 25-45.
    discs = {"Clara": {"75", "85", "95"}, "Média": {"55", "65"}, "Escura": {"25", "35", "45"}}
    for p in food.products:
        roast, agtron = _value(p, "roast_level"), _value(p, "roast_agtron")
        if roast and agtron:
            assert agtron in discs[roast], p.sku


def test_chocolate_proof_fields_match_the_chocolate(food: SeedCatalog) -> None:
    for p in food.products:
        if _type(p) != "chocolate":
            continue
        kind = _value(p, "chocolate_type") or ""
        allergens = _value(p, "allergens") or ""
        lactose = _value(p, "lactose_statement")
        if lactose is not None:
            assert (lactose == "Sim") == ("Leite" in allergens or "leite" in allergens), p.sku
            assert lactose == ("Sim" if "leite" in kind or "branco" in kind else "Não"), p.sku
        gluten = _value(p, "gluten_statement")
        if gluten is not None and allergens:
            assert (gluten == "Contém glúten") == ("trigo" in allergens.casefold()), p.sku


def test_special_coffee_proofs_appear_together(food: SeedCatalog) -> None:
    for p in food.products:
        if _value(p, "sca_score") is not None:
            assert "BSCA" in (_value(p, "coffee_quality_certification") or ""), p.sku
