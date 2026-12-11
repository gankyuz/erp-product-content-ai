"""Which synthetic catalog to generate (T18, ADR 0012 §1).

- ``alimentos`` (default): the MVP niche, only café, mel and chocolate. 90 to
  150 products, sized so that generating and judging the whole catalog fits the
  Groq free plan during the evaluation (ASSUMPTION: project choice, see T10).
- ``multicategoria``: the former catalog of every category (T02), kept to show
  that the rules of other categories still work; olive oil and granola now
  belong to ``alimentos_outros``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from erp_product_content_ai.infrastructure.devtools.seed.food import FOOD_BRANDS, FOOD_KINDS
from erp_product_content_ai.infrastructure.devtools.seed.kinds import (
    BRANDS,
    CATEGORY_WEIGHTS,
    KINDS,
    ProductKind,
)


@dataclass(frozen=True)
class Profile:
    name: str
    kinds: tuple[ProductKind, ...]
    weights: Mapping[str, float]  # share of the catalog per category
    brands: Mapping[str, tuple[str, ...]]
    min_products: int
    max_products: int
    default_products: int

    @property
    def categories(self) -> tuple[str, ...]:
        return tuple(self.weights)


FOOD = Profile(
    name="alimentos",
    kinds=FOOD_KINDS,
    weights={"alimentos": 1.0},
    brands=FOOD_BRANDS,
    min_products=90,
    max_products=150,
    default_products=120,
)
MULTI_CATEGORY = Profile(
    name="multicategoria",
    kinds=KINDS + FOOD_KINDS,
    weights=CATEGORY_WEIGHTS,
    brands={**BRANDS, **FOOD_BRANDS},
    min_products=200,  # T02 card
    max_products=500,
    default_products=300,
)
PROFILES: Mapping[str, Profile] = {p.name: p for p in (FOOD, MULTI_CATEGORY)}
DEFAULT_PROFILE = FOOD.name
