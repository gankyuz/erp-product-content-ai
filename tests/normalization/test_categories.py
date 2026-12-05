"""The ERP category (key, label or Odoo path) resolves to a catalog key."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain import IssueSeverity
from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.normalization import IssueCode, resolve_category


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("cozinha", "cozinha"),
        ("Casa e cozinha", "cozinha"),
        ("casa  e COZINHA ", "cozinha"),
        ("Moda", "moda"),
        ("Suplementos alimentares", "suplementos"),
        ("Alimentação infantil e acessórios de amamentação", "infantil_nbcal"),
        ("All / Brinquedos", "brinquedos"),  # Odoo complete_name (R04-A13)
        ("Infantil / Brinquedos", "brinquedos"),  # most specific segment wins
        ("Moda / Camisetas", "moda"),  # unknown child, known parent
    ],
)
def test_category_resolves_to_catalog_key(catalog: CatalogRules, name: str, key: str) -> None:
    assert resolve_category(name, catalog) == (key, None)


def test_unknown_category_is_a_warning_and_keeps_its_name(catalog: CatalogRules) -> None:
    key, issue = resolve_category(" Eletrônicos ", catalog)
    assert key == "Eletrônicos"
    assert issue is not None
    assert issue.code == IssueCode.UNKNOWN_CATEGORY
    assert issue.severity == IssueSeverity.WARNING
