"""Generator prompt: versioned text files rendered with the product and channel data.

The files live in ``prompts/<version>/``. Changing the text means a new version
folder, so every draft records which prompt produced it (``prompt_version``).

Order matters for Groq's prompt cache (R07-A13): the system message holds the
instructions, the brand guide and the rules of *every* channel, so it is the same
text for every call; only the user message carries the channel and the product.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.resources import files
from string import Template

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content import ChannelLimits, ChannelRules, ValidationFinding
from erp_product_content_ai.domain.content.policies import NBCAL_CATEGORIES
from erp_product_content_ai.domain.shared import Channel

# v2 (T16): explicit ban on safety, compliance, indicated-use and recommendation
# claims without an attribute. v1 stays in prompts/ as history.
PROMPT_VERSION = "v2"

# R02-S2 (A27 to A29, A37): no promotional text, technical description only.
# The Ministry of Health sentence of art. 5 (A28) is checked by the nbcal policy.
NO_PROMOTION_CATEGORIES = NBCAL_CATEGORIES


@dataclass(frozen=True)
class PromptTemplates:
    version: str
    system: Template
    user: Template
    repair: Template

    @classmethod
    def load(cls, version: str = PROMPT_VERSION) -> PromptTemplates:
        folder = files(__package__).joinpath("prompts", version)

        def read(name: str) -> Template:
            return Template(folder.joinpath(name).read_text(encoding="utf-8"))

        return cls(
            version=version,
            system=read("system.md"),
            user=read("user.md"),
            repair=read("repair.md"),
        )

    def system_message(self, brand_style: str, channel_rules: ChannelRules) -> str:
        return self.system.substitute(
            brand_style=brand_style,
            channel_rules=render_channel_rules(channel_rules),
            sensitive_categories=", ".join(
                f"`{c}`" for c in channel_rules.review.sensitive_categories
            ),
        )

    def user_message(self, product: Product, channel: Channel) -> str:
        return self.user.substitute(
            channel=channel.value,
            special_rules=_special_rules(product),
            product=render_product(product),
        )

    def repair_message(self, channel: Channel, errors: Sequence[ValidationFinding]) -> str:
        return self.repair.substitute(channel=channel.value, errors=render_errors(errors))


def render_product(product: Product) -> str:
    """Only the normalized data the text may use (RN-02): name, category and
    attributes. Price, SKU and data issues stay out: the text must not cite them."""
    attributes = [
        {"chave": a.key, "valor": a.value, **({"unidade": a.unit} if a.unit else {})}
        for a in product.attributes
    ]
    data = {"nome": product.name, "categoria": product.category, "atributos": attributes}
    return json.dumps(data, ensure_ascii=False, indent=2)


def render_channel_rules(rules: ChannelRules) -> str:
    """Limits of every channel (RN-03), in a fixed order; meta tags as targets (R03)."""
    return "\n\n".join(
        _render_channel(channel, rules.channels[channel])
        for channel in Channel
        if channel in rules.channels
    )


def _render_channel(channel: Channel, limits: ChannelLimits) -> str:
    lines = [
        f"## Canal `{channel.value}`",
        f"- `title`: no máximo {limits.title_max} caracteres",
        f"- `short_description`: no máximo {limits.short_description_max} caracteres",
        f"- `long_description`: no máximo {limits.long_description_max} caracteres",
        f"- `bullets`: no máximo {limits.bullets_max} tópicos",
    ]
    meta = limits.meta
    if meta is None:
        lines.append("- `meta_title` e `meta_description`: `null` (o canal não tem meta tags)")
    else:
        lines += [
            f"- `meta_title`: alvo de {meta.title_target} caracteres; obrigatório",
            f"- `meta_description`: alvo de {meta.description_target} caracteres e pelo "
            f"menos {meta.description_min_words} palavras; obrigatória",
            f"- os alvos das meta tags não são limite rígido, mas nunca passe de "
            f"{max(meta.title_hard_max, meta.description_hard_max)} caracteres",
        ]
    return "\n".join(lines)


def _special_rules(product: Product) -> str:
    if product.category in NO_PROMOTION_CATEGORIES:
        return (
            f"\nAtenção: a categoria é `{product.category}`. Aplique a regra dos produtos "
            "infantil_nbcal: só descrição técnica, sem texto promocional.\n"
        )
    return ""


def render_errors(errors: Sequence[ValidationFinding]) -> str:
    lines = []
    for finding in errors:
        where = f" no campo `{finding.field}`" if finding.field else ""
        evidence = f' (trecho: "{finding.evidence}")' if finding.evidence else ""
        lines.append(f"- {finding.rule}{where}: {finding.message}{evidence}")
    return "\n".join(lines)
