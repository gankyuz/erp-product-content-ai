from __future__ import annotations

import pytest
from pydantic import ValidationError

from tests.builders import a_product


def test_rn01_blocking_issue_prevents_generation() -> None:
    assert a_product().build().ready_for_generation
    blocked = a_product().with_blocking_issue("missing_attribute", field="material").build()
    assert not blocked.ready_for_generation


def test_rn01_warning_issue_does_not_block() -> None:
    assert a_product().with_issue("unit_guessed").build().ready_for_generation


def test_product_is_frozen() -> None:
    product = a_product().build()
    with pytest.raises(ValidationError):
        product.price = 1.0  # type: ignore[misc]
