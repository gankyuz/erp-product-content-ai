"""Synthetic catalog (T02): contract with config/catalog.yaml, determinism and planted dirt."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("faker")

from erp_product_content_ai.domain.catalog import CatalogRules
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
def catalog() -> SeedCatalog:
    return generate_catalog(CONFIG)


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


def test_size_and_every_category_of_the_catalog(catalog: SeedCatalog) -> None:
    assert len(catalog.products) == 300
    assert {p.category for p in catalog.products} == set(CONFIG.categories)


def test_category_names_are_catalog_labels(catalog: SeedCatalog) -> None:
    for p in catalog.products:
        assert p.template.category == CONFIG.categories[p.category].label


def test_attribute_names_are_catalog_labels(catalog: SeedCatalog) -> None:
    labels = {lbl for attr in CONFIG.attributes.values() for lbl in attr.labels}
    used = {line.attribute for p in catalog.products for line in p.template.attribute_lines}
    assert used <= labels, used - labels
    assert {"EAN", "GTIN"} <= used  # alternative labels show up too


@pytest.mark.parametrize("products", [199, 501])
def test_refuses_catalog_size_outside_card_range(products: int) -> None:
    with pytest.raises(ValueError, match="between 200 and 500"):
        generate_catalog(CONFIG, products=products)


def test_refuses_catalog_category_without_seed_kinds() -> None:
    extra = CONFIG.model_copy(
        update={
            "categories": {
                **CONFIG.categories,
                "pet": CONFIG.categories["perfumaria"].model_copy(update={"label": "Pet"}),
            }
        }
    )
    with pytest.raises(ValueError, match="'pet' has no kinds"):
        generate_catalog(CatalogRules.model_validate(extra.model_dump()))


# --- determinism -------------------------------------------------------------


def test_same_seed_gives_same_catalog_and_manifest(catalog: SeedCatalog) -> None:
    again = generate_catalog(CONFIG)
    assert again == catalog
    assert build_manifest(again, CONFIG) == build_manifest(catalog, CONFIG)


def test_other_seed_gives_other_catalog(catalog: SeedCatalog) -> None:
    other = generate_catalog(CONFIG, seed=catalog.seed + 1)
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


def test_fashion_has_color_and_size_variants_with_sku_each(catalog: SeedCatalog) -> None:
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
    assert any(price > 500 for price in prices)  # exercises RN-05 price threshold


def test_clean_descriptions_have_no_blocked_terms(catalog: SeedCatalog) -> None:
    terms = load_blocked_terms().terms
    for p in catalog.products:
        text = (p.template.description_sale or "").lower()
        hits = [
            t.term
            for t in terms
            if (t.categories is None or p.category in t.categories) and t.term in text
        ]
        assert hits == [], (p.sku, hits)


# --- planted dirt: proportions -----------------------------------------------------


@pytest.mark.parametrize("products", [200, 300, 500])
def test_manifest_has_every_dirt_kind_in_the_requested_share(products: int) -> None:
    catalog = generate_catalog(CONFIG, products=products)
    manifest = build_manifest(catalog, CONFIG)
    for kind, target in DIRT_TARGETS.items():
        entry = manifest["dirt"][kind.value]
        labeled = sum(1 for item in manifest["items"].values() if _has(item, kind))
        assert entry["products"] == labeled == round(products * target), kind


def _has(item: dict[str, object], kind: DirtKind) -> bool:
    dirt = item["dirt"]
    assert isinstance(dirt, list)
    return any(d["kind"] == kind.value for d in dirt)


def test_every_contradiction_subtype_is_planted(catalog: SeedCatalog) -> None:
    subtypes = Counter(d.subtype for p in catalog.products for d in p.dirt if d.subtype)
    assert set(subtypes) == set(ContradictionKind)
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
    catalog: SeedCatalog, net: str, gross: str, subtype: ContradictionKind
) -> None:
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


def test_unit_spellings_from_the_card_appear(catalog: SeedCatalog) -> None:
    # T02 card: "50mm", "5 cm", "0,05m", "1,2 kg", "350ml".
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


def test_manifest_file_lists_every_product_by_sku(catalog: SeedCatalog, tmp_path: Path) -> None:
    path = tmp_path / "data" / "seed_manifest.json"
    write_manifest(catalog, CONFIG, path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert set(manifest["items"]) == {p.sku for p in catalog.products}
    assert manifest["variants"] == sum(len(p.template.variants) for p in catalog.products)
    assert manifest["contradiction_subtypes"] == {
        "conflicting_values": 5,
        "net_weight_above_weight": 5,
        "net_volume_above_capacity": 5,
    }
    item = next(i for i in manifest["items"].values() if i["category"] == "moda")
    assert len(item["variant_skus"]) > 1
