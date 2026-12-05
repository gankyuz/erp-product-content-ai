"""Stage 1 — read products from Odoo 18 (read only).  Task: T03.

One ``RawProduct`` per variant (``product.product``), because the SKU lives on
the variant (R04-A6, A7). Field mapping (docs/research/R04-odoo18-produtos-api.md):

- ``source_id``: variant id; ``sku``: variant ``default_code``.
- ``name``: template name; ``category``: ``categ_id`` display name, the full
  path "Parent / Child" (A13), which normalization accepts.
- ``price``: variant ``lst_price`` = template ``list_price`` + variant
  ``price_extra`` (A7, A12).
- ``active``: variant ``active``.
- ``attributes``: attribute name -> value, from the template attribute lines
  (A8, A11). A line whose value is part of the variant's combination gives
  that value (colour and size of a fashion variant); any other line gives its
  own values. A line with several values that is not in the combination (a
  ``no_variant`` attribute with two values) gives them joined with ", " in
  Odoo's order: the value object is a scalar, and joining keeps every value
  visible to normalization and to the reviewer instead of dropping some.
- ``existing_description``: ``description_ecommerce`` as plain text, not
  ``description_sale``. In Odoo 18 the e-commerce description is the one shown
  on the product page and in the form (A20, A21), and it is where the pipeline
  publishes (RN-07, ADR 0004); ``description_sale`` no longer appears on the
  page and goes to orders and invoices (A1, A17, A20). Reading the field we
  write makes ``only_missing_description()`` drop a product once its content
  is published.
- ``image_urls``: always empty. The seed has no images to check a mapping
  against, ``/web/image`` needs a session for unpublished products (A14, A23),
  and images are out of scope (SPEC §3).

Odoo answers ``False`` for an empty field (A28): it becomes ``None`` or is left
out. Reads go in batches of variants (``search_read`` with ``offset``/``limit``),
with one ``read`` per related model per batch; templates and attribute values
already read are kept for the next batches. Variants without a SKU cannot be
followed through the pipeline: they are skipped with a warning in the log.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.domain.catalog import AttributeValue, CatalogRules, RawProduct
from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection
from erp_product_content_ai.infrastructure.odoo.domain_filter import OdooDomain
from erp_product_content_ai.infrastructure.odoo.rpc import OdooRpc, ProxyFactory, RpcCaller

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings

log = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 200
MULTI_VALUE_SEPARATOR = ", "
READ_METHODS = frozenset({"search", "search_read", "search_count", "read", "fields_get"})

VARIANT_FIELDS = [
    "default_code",
    "product_tmpl_id",
    "lst_price",
    "active",
    "product_template_attribute_value_ids",
]
TEMPLATE_FIELDS = ["name", "categ_id", "description_ecommerce", "attribute_line_ids"]
LINE_FIELDS = ["attribute_id", "value_ids"]
PTAV_FIELDS = ["attribute_line_id", "product_attribute_value_id"]


class ReadOnlyViolationError(RuntimeError):
    """The product source tried an RPC method that is not a read."""


class _ReadOnlyRpc:
    """Lets only read methods through: extraction never writes to Odoo."""

    def __init__(self, rpc: RpcCaller) -> None:
        self._rpc = rpc

    def call(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any:
        if method not in READ_METHODS:
            raise ReadOnlyViolationError(f"the product source only reads; refused {model}.{method}")
        return self._rpc.call(model, method, args, kwargs)


class OdooProductSource:
    """``ProductSource`` over the Odoo 18 external API (XML-RPC), read only."""

    def __init__(
        self,
        conn: OdooConnection,
        catalog: CatalogRules,
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
        proxy_factory: ProxyFactory | None = None,
    ) -> None:
        if batch_size < 1:
            raise ValueError(f"batch_size must be at least 1, got {batch_size}")
        self.conn = conn
        self.catalog = catalog
        self.batch_size = batch_size
        self._proxy_factory = proxy_factory

    @classmethod
    def from_settings(cls, settings: Settings) -> OdooProductSource:
        """Connection from ODOO_*; catalog from ``settings.config_dir`` (category keys)."""
        return cls(settings.odoo_connection(), load_catalog_rules(settings.config_dir))

    def fetch(self, query: ProductQuery) -> Iterator[RawProduct]:
        """Variants matching ``query``, in id order, read lazily batch by batch."""
        rpc = _ReadOnlyRpc(OdooRpc(self.conn, self._proxy_factory))
        category_ids: list[int] | None = None
        if query.categories:
            category_ids = self._category_ids(rpc, query.categories)
            if not category_ids:
                log.warning("no Odoo category matches %s", list(query.categories))
                return
        domain = product_domain(query, category_ids).build()
        # Without active(), archived variants come too (active=False on the RawProduct).
        context = {} if query.only_active else {"active_test": False}
        reader = _VariantReader(rpc)
        remaining = query.max_products
        offset = 0
        while remaining is None or remaining > 0:
            size = self.batch_size if remaining is None else min(self.batch_size, remaining)
            rows: list[dict[str, Any]] = rpc.call(
                "product.product",
                "search_read",
                [domain],
                {
                    "fields": VARIANT_FIELDS,
                    "order": "id",
                    "offset": offset,
                    "limit": size,
                    "context": context,
                },
            )
            offset += len(rows)
            products = reader.to_raw(rows)
            yield from products
            if remaining is not None:
                remaining -= len(products)
            if len(rows) < size:
                return

    def _category_ids(self, rpc: RpcCaller, wanted: Sequence[str]) -> list[int]:
        """Odoo categories named by a catalog key, a catalog label or an Odoo path.

        Compared with ``name`` and ``complete_name`` ignoring case and extra
        spaces, like ``ProductQuery.matches``. Subcategories come along through
        ``child_of`` in the domain.
        """
        names = set()
        for name in wanted:
            key = self.catalog.category_key(name)
            names.add(_fold(self.catalog.categories[key].label if key else name))
        rows = rpc.call("product.category", "search_read", [[]], {"fields": ["complete_name"]})
        return [
            int(row["id"])
            for row in rows
            if _fold(row["complete_name"]) in names
            or _fold(row["complete_name"].rsplit("/", 1)[-1]) in names
        ]


def product_domain(query: ProductQuery, category_ids: Sequence[int] | None) -> OdooDomain:
    """The ``product.product`` domain for a query (ADR 0009, 7.4).

    Always ``sale_ok``: products that are not sold (such as the delivery product
    Odoo creates with ``website_sale``) get no sales content (R04-A4).
    ``max_products`` is not here: it is the ``limit`` of the batched reads.
    """
    domain = OdooDomain().where("sale_ok", "=", True)
    if query.only_active:
        domain = domain.and_where("active", "=", True)
    if query.missing_description_only:
        # `= False` also matches '' on text fields, and Odoo stores an emptied
        # e-commerce description as '' (R04-A18).
        domain = domain.and_where("description_ecommerce", "=", False)
    if category_ids is not None:
        domain = domain.and_where("categ_id", "child_of", list(category_ids))
    return domain


@dataclass(frozen=True)
class _Line:
    attribute: str
    value_ids: tuple[int, ...]


@dataclass(frozen=True)
class _Template:
    name: str
    category: str
    description: str | None
    line_ids: tuple[int, ...]


class _VariantReader:
    """Turns ``product.product`` rows into RawProducts, reading related records in bulk."""

    def __init__(self, rpc: RpcCaller) -> None:
        self._rpc = rpc
        self._templates: dict[int, _Template] = {}
        self._lines: dict[int, _Line] = {}
        self._values: dict[int, str] = {}

    def to_raw(self, rows: list[dict[str, Any]]) -> list[RawProduct]:
        self._load_templates({int(r["product_tmpl_id"][0]) for r in rows})
        ptavs = self._read_ptavs(
            {p for r in rows for p in r["product_template_attribute_value_ids"]}
        )
        products = []
        for row in rows:
            sku = row["default_code"]
            if not isinstance(sku, str) or not sku.strip():
                log.warning("variant %s has no SKU (default_code); skipped", row["id"])
                continue
            template = self._templates[int(row["product_tmpl_id"][0])]
            chosen = dict(ptavs[p] for p in row["product_template_attribute_value_ids"])
            products.append(
                RawProduct(
                    source_id=int(row["id"]),
                    sku=sku,
                    name=template.name,
                    category=template.category,
                    price=float(row["lst_price"]),
                    active=bool(row["active"]),
                    attributes=self._attributes(template, chosen),
                    existing_description=template.description,
                )
            )
        return products

    def _attributes(
        self, template: _Template, chosen: dict[int, int]
    ) -> dict[str, AttributeValue | None]:
        """Attribute name -> value; ``chosen`` maps a line to the variant's value."""
        values: dict[str, list[str]] = {}
        for line_id in template.line_ids:
            line = self._lines[line_id]
            ids = (chosen[line_id],) if line_id in chosen else line.value_ids
            names = values.setdefault(line.attribute, [])
            names += [v for v in (self._values[i] for i in ids) if v not in names]
        return {name: MULTI_VALUE_SEPARATOR.join(vs) for name, vs in values.items() if vs}

    def _load_templates(self, ids: set[int]) -> None:
        missing = sorted(ids - self._templates.keys())
        if not missing:
            return
        rows = self._read("product.template", missing, TEMPLATE_FIELDS)
        line_ids = sorted({i for r in rows for i in r["attribute_line_ids"]} - self._lines.keys())
        lines = self._read("product.template.attribute.line", line_ids, LINE_FIELDS)
        for line in lines:
            self._lines[int(line["id"])] = _Line(
                attribute=" ".join(str(line["attribute_id"][1]).split()),
                value_ids=tuple(int(v) for v in line["value_ids"]),
            )
        self._load_values({v for line in self._lines.values() for v in line.value_ids})
        for row in rows:
            self._templates[int(row["id"])] = _Template(
                name=str(row["name"]),
                category=str(row["categ_id"][1]) if row["categ_id"] else "",
                description=html_to_text(row["description_ecommerce"]),
                line_ids=tuple(int(i) for i in row["attribute_line_ids"]),
            )

    def _load_values(self, ids: set[int]) -> None:
        missing = sorted(ids - self._values.keys())
        for row in self._read("product.attribute.value", missing, ["name"]):
            self._values[int(row["id"])] = str(row["name"])

    def _read_ptavs(self, ids: set[int]) -> dict[int, tuple[int, int]]:
        """PTAV id -> (attribute line id, attribute value id) (R04-A12)."""
        rows = self._read("product.template.attribute.value", sorted(ids), PTAV_FIELDS)
        self._load_values({int(r["product_attribute_value_id"][0]) for r in rows})
        return {
            int(r["id"]): (int(r["attribute_line_id"][0]), int(r["product_attribute_value_id"][0]))
            for r in rows
        }

    def _read(self, model: str, ids: list[int], fields: list[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        rows: list[dict[str, Any]] = self._rpc.call(model, "read", [ids], {"fields": fields})
        return rows


def html_to_text(html: object) -> str | None:
    """Plain text of an Odoo HTML field; ``None`` when empty (``False``, ``<p><br></p>``)."""
    if not isinstance(html, str) or not html.strip():
        return None
    parser = _TextCollector()
    parser.feed(html)
    parser.close()
    return parser.text() or None


class _TextCollector(HTMLParser):
    _BLOCKS = frozenset({"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._BLOCKS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._BLOCKS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def text(self) -> str:
        lines = (" ".join(line.split()) for line in "".join(self._parts).splitlines())
        return "\n".join(line for line in lines if line)


def _fold(text: str) -> str:
    return " ".join(text.split()).casefold()
