"""Integration with the Odoo 18 ERP: the only package that talks to Odoo.

`extract` only reads; `publish` is the only writer (RN-07, ADR 0004).
"""

from erp_product_content_ai.erp.connection import OdooConnection
from erp_product_content_ai.erp.extract import fetch_products
from erp_product_content_ai.erp.publish import publish

__all__ = ["OdooConnection", "fetch_products", "publish"]
