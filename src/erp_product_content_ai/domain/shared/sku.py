"""Stock keeping unit: the product code in the ERP (``default_code`` in Odoo)."""

from __future__ import annotations

from typing import NewType

Sku = NewType("Sku", str)
"""Nominal type over ``str``: marks a value as a SKU without changing validation.

A raw SKU from the ERP is plain ``str`` (it may carry spaces); normalization
produces the ``Sku`` that the other contexts use.
"""
