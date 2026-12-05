"""ProductQuery (ADR 0009, 7.4): immutable, fails early, independent of Odoo."""

from __future__ import annotations

import pytest

from erp_product_content_ai.application import ProductQuery
from tests.builders import a_raw_product


def test_chain_reads_as_the_query() -> None:
    query = (
        ProductQuery.all()
        .active()
        .only_missing_description()
        .in_categories("moda", "cosmeticos")
        .limit(50)
    )
    assert query == ProductQuery(
        only_active=True,
        missing_description_only=True,
        categories=("moda", "cosmeticos"),
        max_products=50,
    )


def test_calls_do_not_change_the_original() -> None:
    base = ProductQuery.all()
    base.active().only_missing_description().in_categories("moda").limit(3)
    assert base == ProductQuery()


def test_categories_accumulate_without_repeats() -> None:
    query = ProductQuery.all().in_categories("moda").in_categories("moda", " Casa  e cozinha ")
    assert query.categories == ("moda", "Casa e cozinha")


@pytest.mark.parametrize("bad", [(), ("",), ("moda", "  ")])
def test_empty_category_fails_early(bad: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="at least one non-empty category"):
        ProductQuery.all().in_categories(*bad)


@pytest.mark.parametrize("bad", [0, -1])
def test_limit_below_one_fails_early(bad: int) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        ProductQuery.all().limit(bad)


def test_matches_active_missing_description_and_category() -> None:
    query = ProductQuery.all().active().only_missing_description().in_categories("moda")
    fashion = a_raw_product().in_category("Moda")
    assert query.matches(fashion.build())
    assert not query.matches(fashion.inactive().build())
    assert not query.matches(fashion.with_description("Texto do fornecedor").build())
    assert query.matches(fashion.with_description("   ").build())
    assert not query.matches(a_raw_product().in_category("Perfumaria").build())
    assert ProductQuery.all().matches(a_raw_product().inactive().build())
