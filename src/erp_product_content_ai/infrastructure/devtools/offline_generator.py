"""A ``ContentGenerator`` that never calls a model: the text states the product data.

For development only (``erp-content review demo-queue``) and as the single
source of the "clean draft" used by the test builders (``a_draft()``) and the
``FakeGenerator`` of tests/fakes/. Production code must not import tests, so
the text recipe lives here and the tests reuse it.

The draft is written in plain Portuguese with the attribute names of the
catalog (``labels[0]`` of config/catalog.yaml) and only the product's own
name and attributes, so every deterministic policy passes unless the caller
appends ``extra_text`` (e.g. a blocked term, to show a finding in the review
queue). The structure follows the brand guide (config/brand_style.yaml):

- short description: one or two sentences (what it is, then the main measure);
- long description in paragraphs: what the product is and its brand; the
  technical data as sentences ("Peso líquido de 280 g."); shelf life and care
  when the product has them. The GTIN stays out of the running text;
- bullets: "Rótulo: valor", one per attribute (the GTIN included);
- meta title "Nome do produto | Loja" and a meta description of one or two
  sentences, within the targets of the site channel.

Texts are cut sentence by sentence (or word by word, never inside a measure) to
the channel limits. Deterministic: the same product gives the same text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime

from erp_product_content_ai.domain.catalog import Attribute, CatalogRules, Product
from erp_product_content_ai.domain.content import (
    ChannelLimits,
    ChannelRules,
    ContentDraft,
    ValidationFinding,
)
from erp_product_content_ai.domain.shared import Channel

OFFLINE_MODEL = "offline"
OFFLINE_PROMPT_VERSION = "offline-v2"
# Targets of the site channel (config/channels.yaml, site.meta) when no channel
# rules are given; the generator is asked to aim at them, not to stop there.
META_TITLE_TARGET = 60
META_DESCRIPTION_TARGET = 155

_DIMENSIONS = ("width", "height", "length", "depth")
_DIMENSION_WORDS = {
    "width": "de largura",
    "height": "de altura",
    "length": "de comprimento",
    "depth": "de profundidade",
}
# Left out of the running text: the GTIN is a code, not a description (bullets only).
_NOT_IN_TEXT = frozenset({"gtin"})
_BULLET_ORDER = {
    key: rank
    for rank, key in enumerate(
        ("brand", "model", "net_volume", "net_weight", "capacity", "weight", *_DIMENSIONS)
        + ("color", "size", "material", "composition", "gender", "age_range")
    )
}
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def draft_from_attributes(
    product: Product,
    channel: Channel,
    *,
    catalog: CatalogRules,
    extra_text: str = "",
    model: str = OFFLINE_MODEL,
    prompt_version: str = OFFLINE_PROMPT_VERSION,
    generated_at: datetime,
    store_name: str | None = None,
    meta_title_target: int = META_TITLE_TARGET,
    meta_description_target: int = META_DESCRIPTION_TARGET,
) -> ContentDraft:
    """A draft whose every fact comes from the product; ``extra_text`` ends the long text."""
    text = _Writer(product, catalog)
    short = " ".join(text.summary())
    long = "\n\n".join(" ".join(p) for p in text.paragraphs() if p)
    if extra_text.strip():
        long = f"{long}\n\n{extra_text.strip()}"
    meta_title = (
        f"{product.name} | {store_name}"
        if store_name and len(product.name) + len(store_name) + 3 <= meta_title_target
        else cut_words(product.name, meta_title_target)
    )
    return ContentDraft(
        sku=product.sku,
        channel=channel,
        title=product.name,
        short_description=short,
        long_description=long,
        bullets=text.bullets(),
        meta_title=meta_title,
        meta_description=fit_sentences(text.summary(), meta_description_target),
        cited_attributes=[a.key for a in product.attributes],
        model=model,
        prompt_version=prompt_version,
        generated_at=generated_at,
    )


class _Writer:
    """The sentences of the text, from the product's attributes and the catalog labels."""

    def __init__(self, product: Product, catalog: CatalogRules) -> None:
        self.product = product
        self.catalog = catalog
        self.by_key = {a.key: a for a in product.attributes}

    def label(self, key: str) -> str:
        definition = self.catalog.attributes.get(key)
        return definition.labels[0] if definition else key.replace("_", " ").capitalize()

    def value(self, key: str) -> str | None:
        attribute = self.by_key.get(key)
        return None if attribute is None else as_text(attribute)

    def opening(self) -> str:
        """What the product is and its brand: "Mel silvestre 280 g, da marca X, modelo Y."""
        parts = [self.product.name]
        brand = self.value("brand")
        if brand and brand.casefold() not in self.product.name.casefold():
            parts.append(f"da marca {brand}")
        if model := self.value("model"):
            parts.append(f"modelo {model}")
        return ", ".join(parts) + "."

    def main_measure(self) -> str | None:
        for key in ("net_volume", "net_weight", "capacity", "weight"):
            if (value := self.value(key)) is not None:
                return f"{self.label(key)} de {value}."
        return self.dimensions()

    def summary(self) -> list[str]:
        """Two sentences: the opening and the main measure (else the first other fact)."""
        second = self.main_measure() or next(iter(self.technical()), None)
        return [s for s in (self.opening(), second) if s]

    def dimensions(self) -> str | None:
        found = [(k, v) for k in _DIMENSIONS if (v := self.value(k)) is not None]
        if not found:
            return None
        listed = [f"{value} {_DIMENSION_WORDS[key]}" for key, value in found]
        joined = listed[0] if len(listed) == 1 else f"{', '.join(listed[:-1])} e {listed[-1]}"
        return f"Dimensões: {joined}."

    def technical(self) -> list[str]:
        """The measures and the descriptive attributes, as sentences."""
        out: list[str] = []
        for key in ("net_volume", "capacity", "net_weight", "weight"):
            if (value := self.value(key)) is not None:
                out.append(f"{self.label(key)} de {value}.")
        if (dimensions := self.dimensions()) is not None:
            out.append(dimensions)
        if (color := self.value("color")) is not None:
            out.append(f"Cor {color.lower()}.")
        if (size := self.value("size")) is not None:
            out.append(f"Tamanho {size}.")
        handled = {
            "brand",
            "model",
            "net_volume",
            "capacity",
            "net_weight",
            "weight",
            "color",
            "size",
            "shelf_life",
            "care_instructions",
            *_DIMENSIONS,
            *_NOT_IN_TEXT,
        }
        for attribute in self.product.attributes:
            if attribute.key not in handled:
                out.append(f"{self.label(attribute.key)}: {as_text(attribute)}.")
        return out

    def care(self) -> list[str]:
        out: list[str] = []
        if (shelf_life := self.value("shelf_life")) is not None:
            out.append(f"{self.label('shelf_life')}: {shelf_life}.")
        if (care := self.value("care_instructions")) is not None:
            out.append(f"{self.label('care_instructions')}: {care}.")
        return out

    def paragraphs(self) -> list[list[str]]:
        return [[self.opening()], self.technical(), self.care()]

    def bullets(self) -> list[str]:
        """ "Rótulo: valor", the most telling first; codes (GTIN) last, so a channel
        with few bullets keeps the description of the product."""
        ranked = sorted(
            self.product.attributes,
            key=lambda a: (a.key in _NOT_IN_TEXT, _BULLET_ORDER.get(a.key, len(_BULLET_ORDER))),
        )
        return [f"{self.label(a.key)}: {as_text(a)}" for a in ranked]


def as_text(attribute: Attribute) -> str:
    """The value as a Brazilian reader writes it: ``5,5 cm``, ``350 ml``, ``sim``."""
    value = attribute.value
    if isinstance(value, bool):
        text = "sim" if value else "não"
    elif isinstance(value, float):
        text = f"{value:g}".replace(".", ",")
    else:
        text = str(value)
    return f"{text} {attribute.unit}" if attribute.unit else text


def cut_words(text: str, limit: int) -> str:
    """At most ``limit`` characters, cut between words (a measure is never split)."""
    if len(text) <= limit:
        return text
    words = text[: limit + 1].split()
    while words and len(" ".join(words)) > limit:
        words.pop()
    return " ".join(words).rstrip(" ,;:")


def fit_sentences(sentences: Sequence[str], limit: int) -> str:
    """The first sentences that fit in ``limit`` characters; the first one cut by words."""
    kept: list[str] = []
    for sentence in sentences:
        if len(" ".join([*kept, sentence])) > limit:
            break
        kept.append(sentence)
    if kept:
        return " ".join(kept)
    return cut_words(sentences[0], limit) if sentences else ""


def fit_text(text: str, limit: int) -> str:
    """``text`` within ``limit``: whole paragraphs and sentences, dropped from the end."""
    if len(text) <= limit:
        return text
    paragraphs = [_SENTENCE_END.split(p) for p in text.split("\n\n")]
    while paragraphs:
        candidate = "\n\n".join(" ".join(p) for p in paragraphs if p)
        if len(candidate) <= limit:
            return candidate
        paragraphs[-1].pop()
        if not paragraphs[-1]:
            paragraphs.pop()
    return cut_words(text, limit)


def append_to_long(draft: ContentDraft, text: str, limit: int | None = None) -> ContentDraft:
    """``text`` as the last paragraph of the long description, within ``limit``: the
    sentences before it are dropped from the end when they do not fit."""
    if not text.strip():
        return draft
    body = draft.long_description
    if limit is not None:
        body = fit_text(body, max(limit - len(text) - 2, 0))
    long = f"{body}\n\n{text.strip()}" if body else text.strip()
    return draft.model_copy(update={"long_description": long})


class OfflineGenerator:
    """``ContentGenerator`` port without a model. ``repair()`` drops the extra text.

    With ``channel_rules``, the draft fits the channel's limits (title,
    descriptions, number and total size of the bullets) and aims at the meta
    targets of the site channel, as a real generator is asked to do, so the
    findings left are the interesting ones.
    """

    def __init__(
        self,
        catalog: CatalogRules,
        channel_rules: ChannelRules | None = None,
        extra_text: str = "",
        *,
        store_name: str | None = None,
    ) -> None:
        self.catalog = catalog
        self.channel_rules = channel_rules
        self.extra_text = extra_text
        self.store_name = store_name

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        return append_to_long(
            self._fit(product, self._draft(product, channel)),
            self.extra_text,
            self._long_limit(channel),
        )

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        return self._fit(product, self._draft(product, channel))

    def _draft(self, product: Product, channel: Channel) -> ContentDraft:
        site = self.channel_rules.channels.get(Channel.SITE) if self.channel_rules else None
        meta = site.meta if site else None
        return draft_from_attributes(
            product,
            channel,
            catalog=self.catalog,
            generated_at=datetime.now(UTC),
            store_name=self.store_name,
            meta_title_target=meta.title_target if meta else META_TITLE_TARGET,
            meta_description_target=meta.description_target if meta else META_DESCRIPTION_TARGET,
        )

    def _limits(self, channel: Channel) -> ChannelLimits | None:
        if self.channel_rules is None:
            return None
        return self.channel_rules.channels.get(channel)

    def _long_limit(self, channel: Channel) -> int | None:
        limits = self._limits(channel)
        return limits.long_description_max if limits else None

    def _fit(self, product: Product, draft: ContentDraft) -> ContentDraft:
        limits = self._limits(draft.channel)
        if limits is None:
            return draft
        bullets = draft.bullets[: limits.bullets_max]
        while limits.bullets_total_max is not None and sum(map(len, bullets)) > (
            limits.bullets_total_max
        ):
            bullets = bullets[:-1]
        fitted = draft.model_copy(
            update={
                "title": cut_words(draft.title, limits.title_max),
                "short_description": fit_text(
                    draft.short_description, limits.short_description_max
                ),
                "long_description": fit_text(draft.long_description, limits.long_description_max),
                "bullets": bullets,
            }
        )
        # Cite only what is still in the text after the cuts (RN-02, cited_attributes).
        text = fitted.all_text()
        cited = [a.key for a in product.attributes if as_text(a) in text]
        return fitted.model_copy(update={"cited_attributes": cited})
