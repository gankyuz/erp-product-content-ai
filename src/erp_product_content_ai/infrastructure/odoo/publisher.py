"""Stage 7 — write approved content back to Odoo 18.  Task: T09.

RN-07: dry run by default. The only writer of generated content to the ERP.
Writes only the e-commerce fields of ADR 0004 (``domain.publishing``) and
refuses ``description_sale`` and any other field before anything leaves.

Decisions (docs/research/R04-odoo18-produtos-api.md):

- **Where.** The four fields live on ``product.template`` (R04-A18, A22): the
  SKU of the item is a variant (``product.product``, A6), so the publisher finds
  the variant by ``default_code`` and writes on its template.
- **Fashion variants share one template**, so one page shows one text for every
  colour and size. The conservative rule: *one text per template, written
  through one variant*. A template with several active variants is published
  only through its **representative**, the variant with the smallest SKU; the
  other variants are refused with a message naming it (their text would
  overwrite the page, and the next run would overwrite it back). The
  representative's text is also refused when it names one of the values that
  set this variant apart from its siblings (its colour, its size): on the
  shared page that would describe one variant only. Both refusals are
  ``success=False`` results; the item stays approved, and a reviewer can edit
  the representative's text into a template text. Values of up to two letters
  (sizes such as "P", "M") are matched with case, longer ones without; whole
  words only. A text that lists every colour is refused too: safe side.
- **HTML.** ``description_ecommerce`` and ``website_description`` are HTML
  fields (A18); the meta fields are plain text (A22). Text is escaped, every
  paragraph (blank-line separated) becomes ``<p>``, single line breaks become
  ``<br>``, and the bullets become a ``<ul>``. Nothing from the model is ever
  read as markup.
- **Language.** All four fields are translatable (A18, A22). Reads and writes go
  with ``context={'lang': <default language of the website>}``, read from the
  first ``website`` record (A30); a fixed ``lang`` can be given instead. With
  ``lang`` other than ``en_US``, Odoo only changes that language unless
  ``en_US`` is inactive (A24): a database with both languages active keeps the
  old English text. Since T20, ``erp-content seed`` installs ``pt_BR`` and makes
  it the site's default language, so writes land in ``pt_BR``. A text written
  before that, in ``en_US`` only (ALI-0017 in the T09 review), is still what
  the ``pt_BR`` site shows: a translatable field without a ``pt_BR`` value is
  read in ``en_US``. Its next publication writes ``pt_BR`` and leaves the
  ``en_US`` value as it was (checked against the development Odoo).
- **Before and after.** The template's current values are read first
  (``PublishResult.before``). In a dry run ``after`` is what would be written
  and nothing is written. In a real write ``after`` is read back from Odoo,
  after its HTML sanitizer, and the write is appended to the audit log
  (``data/runs/audit.jsonl``: date, SKU, channel, template, language, before,
  after, result).
- **Channels.** Only ``site`` has fields in Odoo (ADR 0004); marketplace and
  e-mail content has no destination in the ERP and is refused.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Any

from erp_product_content_ai.domain.content import ContentDraft, ContentItem
from erp_product_content_ai.domain.publishing import ECOMMERCE_FIELDS, NEVER_WRITTEN, PublishResult
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.odoo.connection import OdooConnection
from erp_product_content_ai.infrastructure.odoo.rpc import OdooRpc, ProxyFactory, RpcCaller

if TYPE_CHECKING:
    from erp_product_content_ai.infrastructure.settings import Settings

DEFAULT_AUDIT_LOG = Path("data/runs/audit.jsonl")
TEMPLATE_MODEL = "product.template"
PUBLISHED_FIELDS: tuple[str, ...] = tuple(ECOMMERCE_FIELDS)
HTML_FIELDS = frozenset({"description_ecommerce", "website_description"})  # R04-A18
READ_METHODS = frozenset({"search", "search_read", "read", "fields_get"})


class ForbiddenFieldError(RuntimeError):
    """A write tried a field outside ADR 0004, or a model other than the template."""


def check_writable(model: str, values: Mapping[str, object]) -> None:
    """RN-07, ADR 0004: only the e-commerce fields of ``product.template``.

    ``description_sale`` is named in the message: it goes to orders and invoices.
    """
    if model != TEMPLATE_MODEL:
        raise ForbiddenFieldError(f"the publisher only writes {TEMPLATE_MODEL}, not {model}")
    never = sorted(set(values) & NEVER_WRITTEN)
    if never:
        raise ForbiddenFieldError(
            f"ADR 0004: {', '.join(never)} is never written (copied to orders and invoices)"
        )
    outside = sorted(set(values) - set(PUBLISHED_FIELDS))
    if outside:
        raise ForbiddenFieldError(
            f"ADR 0004: only {', '.join(PUBLISHED_FIELDS)} are written; refused {outside}"
        )


class _GuardedRpc:
    """Reads pass; the only write allowed is ``product.template.write`` on ADR 0004 fields."""

    def __init__(self, rpc: RpcCaller) -> None:
        self._rpc = rpc

    def call(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any:
        if method == "write":
            check_writable(model, args[1])
        elif method not in READ_METHODS:
            raise ForbiddenFieldError(f"the publisher only reads and writes; refused {method}")
        return self._rpc.call(model, method, args, kwargs)


# -- content -> field values --------------------------------------------------


def to_html_paragraphs(text: str) -> str:
    """Escaped text as ``<p>`` paragraphs (blank lines), with ``<br>`` for single breaks."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    return "".join(
        "<p>" + "<br>".join(escape(line.strip()) for line in b.splitlines()) + "</p>"
        for b in blocks
    )


def to_html_list(items: Iterable[str]) -> str:
    entries = [i.strip() for i in items if i.strip()]
    if not entries:
        return ""
    return "<ul>" + "".join(f"<li>{escape(e)}</li>" for e in entries) + "</ul>"


def field_values(draft: ContentDraft) -> dict[str, str]:
    """The ADR 0004 fields for one draft: HTML where Odoo has HTML, plain text elsewhere."""
    values = {
        "description_ecommerce": to_html_paragraphs(draft.short_description)
        + to_html_list(draft.bullets),
        "website_description": to_html_paragraphs(draft.long_description),
        "website_meta_title": draft.meta_title.strip(),
        "website_meta_description": draft.meta_description.strip(),
    }
    check_writable(TEMPLATE_MODEL, values)
    return values


def names_any(text: str, values: Iterable[str]) -> list[str]:
    """Values named in ``text`` as whole words (case kept for values of up to 2 letters)."""
    found = []
    for value in values:
        flags = 0 if len(value) <= 2 else re.IGNORECASE
        if re.search(rf"(?<!\w){re.escape(value)}(?!\w)", text, flags):
            found.append(value)
    return found


# -- the adapter ----------------------------------------------------------------


@dataclass(frozen=True)
class _Target:
    template_id: int
    variant_values: tuple[str, ...]  # values that set this variant apart from its siblings


class _Refused(Exception):
    """The item cannot be published; the message goes to ``PublishResult.error``."""


class OdooPublisher:
    """``Publisher`` over the Odoo 18 external API (XML-RPC). Dry run unless told otherwise."""

    def __init__(
        self,
        conn: OdooConnection,
        *,
        audit_log: Path = DEFAULT_AUDIT_LOG,
        lang: str | None = None,
        proxy_factory: ProxyFactory | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.conn = conn
        self.audit_log = audit_log
        self._lang = lang
        self._proxy_factory = proxy_factory
        self._now = now
        self._rpc: _GuardedRpc | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> OdooPublisher:
        return cls(settings.odoo_connection())

    def publish(self, item: ContentItem, *, dry_run: bool = True) -> PublishResult:
        """Publish ``item.publishable`` on the template of its SKU (see the module notes).

        Problems with the item or in Odoo come back as ``success=False`` with
        the reason; nothing is written for them.
        """
        base = {"sku": item.sku, "channel": item.channel, "dry_run": dry_run}
        draft = item.publishable
        if draft is None:
            return PublishResult(
                **base,
                success=False,
                error=f"RN-07: {item.state.value} content is not publishable",
            )
        if item.channel != Channel.SITE:
            return PublishResult(
                **base,
                success=False,
                error=f"no Odoo field for the {item.channel.value} channel (ADR 0004)",
            )
        after = field_values(draft)
        try:
            rpc = self._connect()
            target = self._target(rpc, item.sku)
            named = names_any(draft.all_text(), target.variant_values)
            if named:
                raise _Refused(
                    f"{item.sku} shares its template with other variants and the text names "
                    f"{', '.join(named)}: the shared page would describe one variant only"
                )
            context = {"lang": self._language(rpc)}
            before = self._read(rpc, target.template_id, context)
        except _Refused as exc:
            return PublishResult(**base, success=False, error=str(exc))
        except Exception as exc:  # an Odoo fault or a network error: this item fails
            return PublishResult(**base, success=False, error=f"{type(exc).__name__}: {exc}")
        if dry_run:
            return PublishResult(**base, success=True, before=before, after=dict(after))
        try:
            rpc.call(TEMPLATE_MODEL, "write", [[target.template_id], after], {"context": context})
            stored = self._read(rpc, target.template_id, context)
        except Exception as exc:
            failed = PublishResult(
                **base, success=False, before=before, error=f"{type(exc).__name__}: {exc}"
            )
            self._audit(failed, target.template_id, context["lang"], before, after)
            return failed
        result = PublishResult(**base, success=True, before=before, after=stored)
        self._audit(result, target.template_id, context["lang"], before, stored)
        return result

    # -- Odoo reads -------------------------------------------------------

    def _connect(self) -> _GuardedRpc:
        if self._rpc is None:
            self._rpc = _GuardedRpc(OdooRpc(self.conn, self._proxy_factory))
        return self._rpc

    def _language(self, rpc: RpcCaller) -> str:
        """The website's default language (R04-A24, A30), or the one given."""
        if self._lang is None:
            sites = rpc.call("website", "search_read", [[]], {"fields": ["default_lang_id"]})
            if not sites or not sites[0]["default_lang_id"]:
                raise _Refused("no website with a default language in Odoo (website_sale?)")
            lang_id = int(sites[0]["default_lang_id"][0])
            langs = rpc.call("res.lang", "read", [[lang_id]], {"fields": ["code"]})
            self._lang = str(langs[0]["code"])
        return self._lang

    def _target(self, rpc: RpcCaller, sku: str) -> _Target:
        fields = ["default_code", "product_tmpl_id", "product_template_attribute_value_ids"]
        found = rpc.call(
            "product.product", "search_read", [[["default_code", "=", sku]]], {"fields": fields}
        )
        if len(found) != 1:
            raise _Refused(f"{len(found)} active variants with SKU {sku} in Odoo; expected 1")
        variant = found[0]
        template_id = int(variant["product_tmpl_id"][0])
        siblings = rpc.call(
            "product.product",
            "search_read",
            [[["product_tmpl_id", "=", template_id]]],
            {"fields": fields},
        )
        if len(siblings) <= 1:
            return _Target(template_id, ())
        skus = sorted(str(s["default_code"]) for s in siblings if s["default_code"])
        if skus and skus[0] != sku:
            raise _Refused(
                f"{sku} shares its template with {len(siblings) - 1} other variant(s); "
                f"the template is published through {skus[0]} only"
            )
        shared = set.intersection(
            *(set(s["product_template_attribute_value_ids"]) for s in siblings)
        )
        own = sorted(set(variant["product_template_attribute_value_ids"]) - shared)
        rows = (
            rpc.call(
                "product.template.attribute.value",
                "read",
                [own],
                {"fields": ["product_attribute_value_id"]},
            )
            if own
            else []
        )
        return _Target(template_id, tuple(str(r["product_attribute_value_id"][1]) for r in rows))

    def _read(self, rpc: RpcCaller, template_id: int, context: dict[str, str]) -> dict[str, Any]:
        rows = rpc.call(
            TEMPLATE_MODEL,
            "read",
            [[template_id]],
            {"fields": list(PUBLISHED_FIELDS), "context": context},
        )
        row = rows[0]
        return {f: (row[f] if isinstance(row.get(f), str) else None) for f in PUBLISHED_FIELDS}

    # -- audit ------------------------------------------------------------

    def _audit(
        self,
        result: PublishResult,
        template_id: int,
        lang: str,
        before: Mapping[str, str | None],
        after: Mapping[str, str | None],
    ) -> None:
        """One JSON line per real write attempt (RN-07)."""
        record = {
            "at": self._now().isoformat(),
            "sku": result.sku,
            "channel": result.channel.value,
            "odoo": {"url": self.conn.url, "db": self.conn.db, "template_id": template_id},
            "lang": lang,
            "success": result.success,
            "error": result.error,
            "before": dict(before),
            "after": dict(after),
        }
        self.audit_log.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_log.open("a", encoding="utf-8") as out:
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
