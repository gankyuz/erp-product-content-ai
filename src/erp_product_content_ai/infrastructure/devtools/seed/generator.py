"""Deterministic synthetic catalog for the development Odoo.  Task: T02.

Categories and attribute names come from config/catalog.yaml: an attribute is
written in Odoo under one of its `labels`, a category under its `label`.
Problems are planted on purpose and labeled per product (see `DirtKind`); the
proportions are in `DIRT_TARGETS`. Same seed + same Faker version = same catalog.

Two profiles (`profiles.py`, T18): `alimentos` (default: café, mel and
chocolate only) and `multicategoria` (the T02 catalog of every category).
Since T18 some products are thin on purpose: recommended attributes of their
category and type left out, labeled `thin_data` (ADR 0011, A.3).
"""

from __future__ import annotations

import copy
import math
import random
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import product as cartesian

from faker import VERSION as FAKER_VERSION
from faker import Faker

from erp_product_content_ai.domain.catalog import PRODUCT_TYPE, AttributeKind, CatalogRules
from erp_product_content_ai.infrastructure.devtools.seed import units
from erp_product_content_ai.infrastructure.devtools.seed.kinds import (
    ALWAYS_PRESENT,
    GENERATED_KEYS,
    SKU_PREFIX,
    VARIANT_KEYS,
    ProductKind,
)
from erp_product_content_ai.infrastructure.devtools.seed.models import (
    DIRT_TARGETS,
    ContradictionKind,
    DirtKind,
    DirtLabel,
    SeedCatalog,
    SeedProduct,
)
from erp_product_content_ai.infrastructure.devtools.seed.profiles import (
    DEFAULT_PROFILE,
    PROFILES,
    Profile,
)
from erp_product_content_ai.infrastructure.odoo import AttributeLine, TemplateSpec, VariantSpec

DEFAULT_SEED = 20261125
DEFAULT_PRODUCTS = PROFILES[DEFAULT_PROFILE].default_products
MIN_PRODUCTS = PROFILES[DEFAULT_PROFILE].min_products
MAX_PRODUCTS = PROFILES[DEFAULT_PROFILE].max_products
ALT_LABEL_SHARE = 0.15  # clean products sometimes use another accepted label ("EAN")
COMPACT_SHARE = 0.15  # clean measures sometimes have no space ("350ml")
# Recommended attributes a thin product lacks (ASSUMPTION: project choice).
THIN_MISSING = (2, 4)


def generate_catalog(
    catalog: CatalogRules,
    *,
    products: int | None = None,
    seed: int = DEFAULT_SEED,
    profile: str = DEFAULT_PROFILE,
) -> SeedCatalog:
    """``products`` defaults to the profile's size; outside its range, ValueError."""
    chosen = PROFILES.get(profile)
    if chosen is None:
        raise ValueError(f"unknown seed profile {profile!r}; use one of {sorted(PROFILES)}")
    total = chosen.default_products if products is None else products
    if not chosen.min_products <= total <= chosen.max_products:
        raise ValueError(
            f"products must be between {chosen.min_products} and {chosen.max_products} "
            f"for the {chosen.name!r} profile"
        )
    check_kinds(catalog, chosen)
    return _Generator(catalog, seed, chosen).run(total)


def check_kinds(catalog: CatalogRules, profile: Profile | None = None) -> None:
    """Fail early when config/catalog.yaml and the seed's product kinds drift apart."""
    profile = profile or PROFILES[DEFAULT_PROFILE]
    problems = []
    for cat_key in profile.categories:
        cat = catalog.categories.get(cat_key)
        kinds = [k for k in profile.kinds if k.category == cat_key]
        if cat is None:
            problems.append(f"category {cat_key!r} of the {profile.name!r} profile is unknown")
            continue
        if not kinds or (cat_key not in profile.brands and not all(k.brands for k in kinds)):
            problems.append(f"category {cat_key!r} has no kinds or brands in the seed")
        for kind in kinds:
            provided = _provided_keys(kind) | GENERATED_KEYS
            expected = set(cat.required) | set(
                catalog.recommended_for(cat_key, _type_of(kind, catalog))
            )
            missing = expected - provided
            if missing:
                problems.append(f"{kind.name!r} cannot fill {sorted(missing)}")
    for kind in profile.kinds:
        if kind.category not in profile.weights:
            problems.append(f"{kind.name!r}: category {kind.category!r} not in the profile")
        for key in _all_keys(kind) | set(ALWAYS_PRESENT):
            attr = catalog.attributes.get(key)
            if attr is None:
                problems.append(f"{kind.name!r}: unknown attribute {key!r}")
            elif attr.unit is not None and attr.unit not in units.ALTERNATIVES:
                problems.append(f"{key!r}: no unit spellings for {attr.unit!r} in seed/units.py")
    if problems:
        raise ValueError("seed kinds do not match config/catalog.yaml: " + "; ".join(problems))


def _type_of(kind: ProductKind, catalog: CatalogRules) -> str | None:
    values = kind.options.get(PRODUCT_TYPE, ())
    return catalog.product_type_key(kind.category, str(values[0])) if values else None


def _provided_keys(kind: ProductKind) -> set[str]:
    """Attributes every product of the kind gets (recommended ones must be here)."""
    keys = set(kind.options) | set(kind.derived)
    if kind.presets:
        keys |= set.intersection(*(_filled(p) for p in kind.presets))
    for group in kind.groups:
        keys |= set.intersection(*(_filled(g) for g in group))
    return keys


def _all_keys(kind: ProductKind) -> set[str]:
    """Attributes some product of the kind may get."""
    keys = set(kind.options) | set(kind.derived)
    for choice in (*kind.presets, *(g for group in kind.groups for g in group)):
        keys |= _filled(choice)
    return keys


def _filled(choice: Mapping[str, object]) -> set[str]:
    return {k for k, v in choice.items() if v is not None and not k.startswith("_")}


@dataclass
class _Attr:
    key: str
    label: str
    values: tuple[str, ...] = ()  # text; several only for variant attributes
    amount: float | None = None  # measures, in the canonical unit of the catalog
    unit: str | None = None
    spelling: str | None = None  # measure written on purpose in another way
    compact: bool = False

    def text(self) -> str:
        """The value as it goes into Odoo (single-valued attributes)."""
        if self.amount is None:
            return self.values[0]
        assert self.unit is not None
        return self.spelling or units.clean(self.amount, self.unit, compact=self.compact)


@dataclass
class _Draft:
    sku: str
    category: str
    kind: ProductKind
    brand: str
    name: str
    price: float
    description: str | None
    attrs: list[_Attr]
    dirt: list[DirtLabel] = field(default_factory=list)

    def attr(self, key: str) -> _Attr | None:
        return next((a for a in self.attrs if a.key == key), None)

    def measures(self) -> list[_Attr]:
        return [a for a in self.attrs if a.amount is not None]


class _Generator:
    def __init__(self, catalog: CatalogRules, seed: int, profile: Profile) -> None:
        self.catalog = catalog
        self.seed = seed
        self.profile = profile
        self.fake = Faker("pt_BR")
        self.fake.seed_instance(seed)
        self.rng: random.Random = self.fake.random
        self.counters: dict[str, int] = {}
        self.names: set[str] = set()

    # -- top level ----------------------------------------------------------

    def run(self, total: int) -> SeedCatalog:
        n_dup = self._target(DirtKind.NEAR_DUPLICATE, total)
        base = [
            self._new_product(cat)
            for cat, n in self._allocate(total - n_dup).items()
            for _ in range(n)
        ]
        self._plant(base, total)
        duplicates = self._near_duplicates(base, n_dup)
        return SeedCatalog(
            seed=self.seed,
            profile=self.profile.name,
            faker_version=FAKER_VERSION,
            products=tuple(self._render(d) for d in base + duplicates),
        )

    def _target(self, kind: DirtKind, total: int) -> int:
        return round(total * DIRT_TARGETS[kind])

    def _allocate(self, n: int) -> dict[str, int]:
        """Products per category, proportional to CATEGORY_WEIGHTS (largest remainder)."""
        keys = list(self.profile.categories)
        weights = self.profile.weights
        weight_sum = sum(weights[k] for k in keys)
        quotas = {k: n * weights[k] / weight_sum for k in keys}
        counts = {k: math.floor(q) for k, q in quotas.items()}
        by_remainder = sorted(keys, key=lambda k: quotas[k] - counts[k], reverse=True)
        for k in by_remainder[: n - sum(counts.values())]:
            counts[k] += 1
        return counts

    def _next_sku(self, category: str) -> str:
        self.counters[category] = self.counters.get(category, 0) + 1
        return f"{SKU_PREFIX[category]}-{self.counters[category]:04d}"

    # -- clean products -------------------------------------------------------

    def _new_product(self, category: str) -> _Draft:
        kinds = [k for k in self.profile.kinds if k.category == category]
        for _ in range(50):
            kind = self.rng.choices(kinds, weights=[k.share for k in kinds])[0]
            brand = self.rng.choice(kind.brands or self.profile.brands[category])
            values = self._pick_values(kind)
            forms = self._forms(kind, values)
            name = f"{kind.name.format(**forms)} {brand}"
            if name not in self.names:
                break
        else:  # every draw collided: keep the last one, made unique
            name = f"{name} {len(self.names)}"
        self.names.add(name)
        return _Draft(
            sku=self._next_sku(category),
            category=category,
            kind=kind,
            brand=brand,
            name=name,
            price=self._price(*self._price_range(kind, values)),
            description=self.rng.choice(kind.blurbs).format(**forms),
            attrs=self._attributes(category, kind, brand, values),
        )

    def _price_range(
        self, kind: ProductKind, values: Mapping[str, str | int | tuple[str, ...]]
    ) -> tuple[float, float]:
        weight = values.get("net_weight")
        if isinstance(weight, int) and weight in kind.price_by_weight:
            return kind.price_by_weight[weight]
        return kind.price

    def _pick_values(self, kind: ProductKind) -> dict[str, str | int | tuple[str, ...]]:
        values: dict[str, str | int | tuple[str, ...]] = {}
        if kind.presets:
            values.update(self.rng.choice(kind.presets))
        for group in kind.groups:
            chosen = self.rng.choice(group)
            values.update({k: v for k, v in chosen.items() if v is not None})
        for key, options in kind.options.items():
            if key in kind.multi:
                values[key] = self._pick_many(key, options, *kind.multi[key])
            else:
                values[key] = self.rng.choice(options)
        for key, (source, low, high) in kind.derived.items():
            base = values[source]
            assert isinstance(base, int)
            values[key] = max(base, 5 * math.ceil(base * self.rng.uniform(low, high) / 5))
        return values

    def _pick_many(
        self, key: str, options: Sequence[str | int], low: int, high: int
    ) -> tuple[str, ...]:
        k = min(self.rng.randint(low, high), len(options))
        if key == "size":  # a contiguous run of sizes, in order
            start = self.rng.randint(0, len(options) - k)
            return tuple(str(o) for o in options[start : start + k])
        picked = set(self.rng.sample(range(len(options)), k))
        return tuple(str(o) for i, o in enumerate(options) if i in picked)

    def _forms(
        self, kind: ProductKind, values: dict[str, str | int | tuple[str, ...]]
    ) -> dict[str, str]:
        forms = {}
        for key, value in values.items():
            if isinstance(value, tuple):
                continue
            if key.startswith("_"):  # name-only part
                forms[key] = str(value)
                continue
            unit = self.catalog.attributes[key].unit
            if unit is not None:
                forms[key] = units.clean(float(value), unit)
            else:
                forms[key] = kind.forms.get(key, {}).get(str(value), str(value).lower())
        return forms

    def _attributes(
        self,
        category: str,
        kind: ProductKind,
        brand: str,
        values: dict[str, str | int | tuple[str, ...]],
    ) -> list[_Attr]:
        cat = self.catalog.categories[category]
        recommended = self.catalog.recommended_for(category, _type_of(kind, self.catalog))
        wanted = {k for k in values if not k.startswith("_")}
        wanted |= set(cat.required) | set(recommended) | set(ALWAYS_PRESENT)
        attrs = []
        for key, definition in self.catalog.attributes.items():  # catalog order
            if key not in wanted:
                continue
            value = values[key] if key in values else self._generated(key, brand)
            label = self._label(key)
            if definition.kind == AttributeKind.TEXT:
                texts = value if isinstance(value, tuple) else (str(value),)
                attrs.append(_Attr(key, label, values=texts))
            else:
                assert isinstance(value, int)
                attrs.append(_Attr(key, label, amount=float(value), unit=definition.unit))
        return attrs

    def _label(self, key: str) -> str:
        labels = self.catalog.attributes[key].labels
        if len(labels) > 1 and self.rng.random() < ALT_LABEL_SHARE:
            return self.rng.choice(labels[1:])
        return labels[0]

    def _generated(self, key: str, brand: str) -> str:
        if key == "brand":
            return brand
        if key == "model":
            initials = "".join(w[0] for w in re.findall(r"\w+", _ascii(brand)) if w[0].isalpha())
            return f"{initials.upper()}-{self.fake.numerify('###')}"
        if key == "gtin":
            return self._gtin()
        # ASSUMPTION: registration numbers are random digits; their official
        # formats were not researched. They are fictitious on purpose.
        if key == "anvisa_registration":
            return str(self.fake.numerify("#############"))
        if key == "anvisa_notification":
            return str(self.fake.numerify("###########"))
        if key == "inmetro_registration":
            return f"{self.fake.numerify('######')}/{self.rng.choice((2024, 2025, 2026))}"
        raise ValueError(f"no generator for attribute {key!r}")

    def _gtin(self) -> str:
        # ASSUMPTION: 13-digit EAN with GS1 mod-10 check digit and the 789 prefix
        # seen on Brazilian products; the numbers are random, not real products.
        body = "789" + self.fake.numerify("#########")
        total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body))
        return body + str((10 - total % 10) % 10)

    def _price(self, low: float, high: float) -> float:
        """Retail-looking price in R$: whole reais + 0.90 (e.g. 49.90)."""
        return round(math.floor(self.rng.uniform(low, max(low, high - 0.9))) + 0.9, 2)

    # -- planted dirt ---------------------------------------------------------

    def _plant(self, base: list[_Draft], total: int) -> None:
        self._plant_thin_data(base, self._target(DirtKind.THIN_DATA, total))
        contradictory = self._plant_contradictions(
            base, self._target(DirtKind.CONTRADICTORY_ATTRIBUTES, total)
        )
        missing = self._plant_missing_required(
            [d for d in base if d.sku not in contradictory],
            self._target(DirtKind.MISSING_REQUIRED_ATTRIBUTE, total),
        )
        ambiguous = self._plant_ambiguous_units(
            [d for d in base if d.sku not in contradictory | missing],
            self._target(DirtKind.AMBIGUOUS_UNIT, total),
        )
        # Contradiction details quote the values, so their spelling stays as written.
        self._plant_mixed_units(
            [d for d in base if d.sku not in ambiguous | contradictory],
            self._target(DirtKind.MIXED_UNITS, total),
        )
        for draft in base:  # clean spelling variations, not dirt
            for attr in draft.measures():
                attr.compact = attr.spelling is None and self.rng.random() < COMPACT_SHARE
        no_text = self._sample(base, self._target(DirtKind.MISSING_DESCRIPTION, total))
        for d in no_text:
            d.description = None
            d.dirt.append(
                DirtLabel(kind=DirtKind.MISSING_DESCRIPTION, detail="no description_sale")
            )
        others = [d for d in base if d not in no_text]
        for d in self._sample(others, self._target(DirtKind.SUPPLIER_TEXT, total)):
            d.description = self._supplier_text(d)
            d.dirt.append(
                DirtLabel(
                    kind=DirtKind.SUPPLIER_TEXT, detail="description_sale copied from supplier"
                )
            )

    def _sample(self, drafts: list[_Draft], n: int) -> list[_Draft]:
        return self.rng.sample(drafts, min(n, len(drafts)))

    def _choose(
        self, drafts: list[_Draft], n: int, eligible: Callable[[_Draft], bool]
    ) -> list[_Draft]:
        return self._sample([d for d in drafts if eligible(d)], n)

    # thin records ---------------------------------------------------------------

    def _thinnable(self, d: _Draft) -> list[str]:
        """Recommended attributes a thin product may lack: not the required ones,
        the product type nor the measures (which carry the unit dirt)."""
        recommended = self.catalog.recommended_for(d.category, _type_of(d.kind, self.catalog))
        required = set(self.catalog.required_for(d.category))
        return [
            k
            for k in recommended
            if k not in required and k != PRODUCT_TYPE and (a := d.attr(k)) and a.amount is None
        ]

    def _plant_thin_data(self, base: list[_Draft], n: int) -> None:
        """Thin records (ADR 0011, A.3): some recommended attributes and every
        optional descriptive one left out; the rich ones keep everything."""
        low, high = THIN_MISSING
        for d in self._choose(base, n, lambda d: bool(self._thinnable(d))):
            pool = self._thinnable(d)
            count = self.rng.randint(min(low, len(pool)), min(high, len(pool)))
            dropped = self.rng.sample(pool, count)
            keep = set(self.catalog.expected_for(d.category)) | set(ALWAYS_PRESENT) | {PRODUCT_TYPE}
            keep |= set(self.catalog.recommended_for(d.category, _type_of(d.kind, self.catalog)))
            d.attrs = [
                a
                for a in d.attrs
                if a.key not in dropped
                and (a.key in keep or a.amount is not None or a.key in VARIANT_KEYS)
            ]
            missing = tuple(k for k in self.catalog.attributes if k in dropped)
            d.dirt.append(
                DirtLabel(
                    kind=DirtKind.THIN_DATA,
                    missing=missing,
                    detail=f"thin record: recommended {', '.join(missing)} left out",
                )
            )

    # contradictions -----------------------------------------------------------

    def _plant_contradictions(self, base: list[_Draft], n: int) -> set[str]:
        """Rotate over the subtypes T04 detects that the catalog can show (the food
        catalog has no volumes), so each of them is present."""
        subtypes = [s for s in ContradictionKind if any(self._can_contradict(d, s) for d in base)]
        chosen: set[str] = set()
        for i in range(n):
            subtype = subtypes[i % len(subtypes)]
            pool = [d for d in base if d.sku not in chosen and self._can_contradict(d, subtype)]
            if not pool:
                continue
            draft = self.rng.choice(pool)
            draft.dirt.append(self._contradict(draft, subtype))
            chosen.add(draft.sku)
        return chosen

    def _can_contradict(self, d: _Draft, subtype: ContradictionKind) -> bool:
        if subtype == ContradictionKind.NET_WEIGHT_ABOVE_WEIGHT:
            return d.attr("net_weight") is not None and d.attr("weight") is not None
        if subtype == ContradictionKind.NET_VOLUME_ABOVE_CAPACITY:
            return d.attr("net_volume") is not None and d.attr("capacity") is not None
        return bool(self._conflictable(d))

    def _conflictable(self, d: _Draft) -> list[_Attr]:
        """Attributes that accept a second label and have another possible value."""
        out = []
        for a in d.attrs:
            if len(self.catalog.attributes[a.key].labels) < 2:
                continue
            options = d.kind.options.get(a.key, ())
            if a.amount is not None or a.key in GENERATED_KEYS or len(options) > 1:
                out.append(a)
        return out

    def _contradict(self, d: _Draft, subtype: ContradictionKind) -> DirtLabel:
        kind = DirtKind.CONTRADICTORY_ATTRIBUTES
        if subtype == ContradictionKind.CONFLICTING_VALUES:
            attr = self.rng.choice(self._conflictable(d))
            label = self.rng.choice(
                [lbl for lbl in self.catalog.attributes[attr.key].labels if lbl != attr.label]
            )
            twin = _Attr(attr.key, label, unit=attr.unit)
            if attr.amount is not None:
                # Smaller than the original, so net <= gross relations stay true.
                twin.amount = float(
                    max(1, math.floor(attr.amount * self.rng.choice((0.5, 0.6, 0.75))))
                )
            elif attr.key in GENERATED_KEYS:
                twin.values = (self._generated(attr.key, d.brand),)
            else:
                others = [str(o) for o in d.kind.options[attr.key] if str(o) != attr.values[0]]
                twin.values = (self.rng.choice(others),)
            d.attrs.insert(d.attrs.index(attr) + 1, twin)
            detail = f"{attr.label}={attr.text()!r} but {twin.label}={twin.text()!r}"
            return DirtLabel(kind=kind, subtype=subtype, attribute=attr.key, detail=detail)

        net_key, gross_key = (
            ("net_weight", "weight")
            if subtype == ContradictionKind.NET_WEIGHT_ABOVE_WEIGHT
            else ("net_volume", "capacity")
        )
        net, gross = d.attr(net_key), d.attr(gross_key)
        assert net is not None and gross is not None and net.amount is not None
        gross.amount = float(max(1, math.floor(net.amount * self.rng.uniform(0.6, 0.9))))
        detail = f"{net.label}={net.text()!r} is above {gross.label}={gross.text()!r}"
        return DirtLabel(kind=kind, subtype=subtype, attribute=net_key, detail=detail)

    # missing required attribute -----------------------------------------------

    def _droppable(self, d: _Draft) -> list[str]:
        required = self.catalog.categories[d.category].required
        return [k for k in required if k not in VARIANT_KEYS and d.attr(k) is not None]

    def _plant_missing_required(self, drafts: list[_Draft], n: int) -> set[str]:
        chosen = self._choose(drafts, n, lambda d: bool(self._droppable(d)))
        for d in chosen:
            keys = self._droppable(d)
            specific = [k for k in keys if k != "brand"]
            key = (
                self.rng.choice(specific)
                if specific and self.rng.random() < 0.6
                else self.rng.choice(keys)
            )
            attr = d.attr(key)
            assert attr is not None
            d.attrs.remove(attr)
            d.dirt.append(
                DirtLabel(
                    kind=DirtKind.MISSING_REQUIRED_ATTRIBUTE,
                    attribute=key,
                    detail=f"{attr.label} is required in {d.category} and was left out",
                )
            )
        return {d.sku for d in chosen}

    # units ----------------------------------------------------------------------

    def _plant_ambiguous_units(self, drafts: list[_Draft], n: int) -> set[str]:
        def candidates(d: _Draft) -> list[_Attr]:
            return [a for a in d.measures() if a.unit and units.ambiguous(a.amount or 0, a.unit)]

        chosen = self._choose(drafts, n, lambda d: bool(candidates(d)))
        for d in chosen:
            attr = self.rng.choice(candidates(d))
            assert attr.unit is not None and attr.amount is not None
            attr.spelling = units.ambiguous(attr.amount, attr.unit)
            meaning = f"means {units.clean(attr.amount, attr.unit)}"
            d.dirt.append(
                DirtLabel(
                    kind=DirtKind.AMBIGUOUS_UNIT,
                    attribute=attr.key,
                    detail=f"{attr.label}={attr.spelling!r} ({meaning})",
                )
            )
        return {d.sku for d in chosen}

    def _plant_mixed_units(self, drafts: list[_Draft], n: int) -> None:
        def candidates(d: _Draft) -> list[_Attr]:
            return [
                a
                for a in d.measures()
                if a.spelling is None and a.unit and units.mixed(a.amount or 0, a.unit)
            ]

        for d in self._choose(drafts, n, lambda d: bool(candidates(d))):
            pool = candidates(d)
            picked = self.rng.sample(pool, self.rng.randint(1, len(pool)))
            for attr in picked:
                assert attr.unit is not None and attr.amount is not None
                attr.spelling = self.rng.choice(units.mixed(attr.amount, attr.unit))
            for attr in sorted(picked, key=d.attrs.index):
                d.dirt.append(
                    DirtLabel(
                        kind=DirtKind.MIXED_UNITS,
                        attribute=attr.key,
                        detail=f"{attr.label}={attr.spelling!r} (canonical unit {attr.unit})",
                    )
                )

    # descriptions -----------------------------------------------------------------

    def _supplier_text(self, d: _Draft) -> str:
        """All caps, logistics codes and boilerplate, like a supplier spreadsheet."""
        return " ".join(
            (
                f"{_ascii(d.name).upper()}.",
                f"COD. FORN.: {self.fake.bothify('??-#####').upper()}.",
                f"CX C/ {self.rng.choice((6, 12, 24))} UN.",
                f"FORNECEDOR: {self.fake.company().upper()}.",
                self.rng.choice(
                    (
                        "IMAGEM MERAMENTE ILUSTRATIVA.",
                        "CONSULTAR DISPONIBILIDADE DE ESTOQUE.",
                        "PRODUTO SUJEITO A ALTERACAO SEM AVISO PREVIO.",
                    )
                ),
            )
        )

    # near duplicates ----------------------------------------------------------------

    def _near_duplicates(self, base: list[_Draft], n: int) -> list[_Draft]:
        originals = self._sample([d for d in base if not d.dirt], n)
        duplicates = []
        for original in originals:
            dup = copy.deepcopy(original)
            dup.sku = self._next_sku(original.category)
            dup.name = self._near_name(original)
            dup.price = self._price(original.price * 0.95, original.price * 1.05)
            dup.dirt = [
                DirtLabel(
                    kind=DirtKind.NEAR_DUPLICATE,
                    related_sku=original.sku,
                    detail=f"same product as {original.sku} ({original.name!r})",
                )
            ]
            duplicates.append(dup)
        return duplicates

    def _near_name(self, d: _Draft) -> str:
        without_brand = d.name[: -len(d.brand)].rstrip()
        mutations: list[Callable[[str], str]] = [  # applied in this order
            lambda _: f"{d.brand} {without_brand}",
            str.upper,
            _ascii,
            lambda s: re.sub(r"(\d) (ml|g|cm)\b", r"\1\2", s),
            lambda s: s.replace(" de ", " ", 1),
            lambda s: s.replace(" ", "  ", 1),
        ]
        for _ in range(50):
            name = d.name
            picked = self.rng.sample(mutations, self.rng.randint(1, 2))
            for mutate in sorted(picked, key=mutations.index):
                name = mutate(name)
            if name != d.name and name not in self.names:
                self.names.add(name)
                return name
        raise RuntimeError(f"could not derive a near-duplicate name from {d.name!r}")

    # rendering ----------------------------------------------------------------------

    def _render(self, d: _Draft) -> SeedProduct:
        lines = tuple(
            AttributeLine(
                attribute=a.label,
                values=a.values if a.amount is None else (a.text(),),
                creates_variants=a.key in VARIANT_KEYS,
            )
            for a in d.attrs
        )
        variant_lines = [line for line in lines if line.creates_variants]
        combos = list(cartesian(*(line.values for line in variant_lines)))
        variants = tuple(
            VariantSpec(
                sku=d.sku if len(combos) == 1 else "-".join((d.sku, *map(_code, combo))),
                combination={
                    line.attribute: v for line, v in zip(variant_lines, combo, strict=True)
                },
            )
            for combo in combos
        )
        template = TemplateSpec(
            name=d.name,
            category=self.catalog.categories[d.category].label,
            list_price=d.price,
            description_sale=d.description,
            attribute_lines=lines,
            variants=variants,
        )
        return SeedProduct(sku=d.sku, category=d.category, template=template, dirt=tuple(d.dirt))


def _ascii(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _code(value: str) -> str:
    """SKU suffix for a variant value: "Azul-marinho" -> "AZUM", "42" -> "42"."""
    words: list[str] = re.findall(r"[A-Za-z0-9]+", _ascii(value))
    return (words[0][:3] + "".join(w[0] for w in words[1:])).upper()
