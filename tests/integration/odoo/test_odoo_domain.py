"""OdooDomain: fluent, immutable builder of Odoo search domains (ADR 0009, 7.4)."""

from __future__ import annotations

import pytest

from erp_product_content_ai.infrastructure.odoo import OdooDomain


def test_builds_the_domain_list_sent_over_xmlrpc() -> None:
    domain = OdooDomain().where("active", "=", True).and_where("categ_id", "in", [3, 4])
    assert domain.build() == [["active", "=", True], ["categ_id", "in", [3, 4]]]


def test_empty_domain_means_every_record() -> None:
    assert OdooDomain().build() == []


def test_calls_do_not_change_the_original() -> None:
    base = OdooDomain().where("active", "=", True)
    base.and_where("sale_ok", "=", True)
    assert base.build() == [["active", "=", True]]


def test_build_returns_a_fresh_list() -> None:
    domain = OdooDomain().where("active", "=", True)
    domain.build().append(["x", "=", 1])
    assert domain.build() == [["active", "=", True]]


def test_where_twice_or_and_where_first_fails_early() -> None:
    with pytest.raises(ValueError, match=r"where\(\) starts the domain"):
        OdooDomain().where("a", "=", 1).where("b", "=", 2)
    with pytest.raises(ValueError, match=r"needs a where\(\) first"):
        OdooDomain().and_where("a", "=", 1)


def test_condition_needs_field_and_operator() -> None:
    with pytest.raises(ValueError, match="needs a field and an operator"):
        OdooDomain().where(" ", "=", 1)
