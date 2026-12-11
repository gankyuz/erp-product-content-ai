"""Integration with the Odoo 18 ERP: the only package that talks to Odoo.

`OdooProductSource` only reads; `OdooPublisher` is the only writer of generated
content (RN-07, ADR 0004). `catalog_writer` only seeds a development Odoo with the synthetic
catalog (T02, ADR 0007), and puts it in pt_BR and BRL (T20); it refuses non-local
hosts unless explicitly allowed.
"""

from erp_product_content_ai.infrastructure.odoo.catalog_spec import (
    AttributeLine,
    TemplateSpec,
    VariantSpec,
)
from erp_product_content_ai.infrastructure.odoo.catalog_writer import (
    DEV_CURRENCY,
    DEV_LANGUAGE,
    LOCAL_HOSTS,
    CatalogWriteError,
    CatalogWriter,
    CatalogWriteReport,
    LocalizationReport,
    OdooLocalizer,
    RemoteOdooRefusedError,
    TemplateOutcome,
    ensure_local_odoo,
    localize_odoo,
    write_catalog,
)
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection
from erp_product_content_ai.infrastructure.odoo.domain_filter import OdooDomain
from erp_product_content_ai.infrastructure.odoo.product_source import OdooProductSource
from erp_product_content_ai.infrastructure.odoo.publisher import OdooPublisher
from erp_product_content_ai.infrastructure.odoo.rpc import (
    OdooLoginError,
    OdooRpc,
    ProxyFactory,
    RpcCaller,
)

__all__ = [
    "DEV_CURRENCY",
    "DEV_LANGUAGE",
    "LOCAL_HOSTS",
    "AttributeLine",
    "CatalogWriteError",
    "CatalogWriteReport",
    "CatalogWriter",
    "LocalizationReport",
    "OdooConnection",
    "OdooDomain",
    "OdooLocalizer",
    "OdooLoginError",
    "OdooProductSource",
    "OdooPublisher",
    "OdooRpc",
    "ProxyFactory",
    "RemoteOdooRefusedError",
    "RpcCaller",
    "TemplateOutcome",
    "TemplateSpec",
    "VariantSpec",
    "ensure_local_odoo",
    "localize_odoo",
    "write_catalog",
]
