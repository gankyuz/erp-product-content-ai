"""The hand-written cases of tests/fixtures/fidelity/hidden_hallucinations.yaml.

Each case becomes a normalized ``Product`` and a ``ContentDraft`` whose
``field`` holds the case text and whose other fields are empty, so the draft says
exactly the case text and nothing else (H09 depends on it: the product name says
"cerâmica"). The channel is the case's optional ``channel`` key, ``email`` by
default: email has no meta tags, so empty fields break no channel rule there, and
the case texts fit its limits. On ``site`` (H13), the empty meta tags the case
leaves out are mandatory, so the length findings on *those other* fields say
nothing about the case (see ``HiddenCase.about_the_case``).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from erp_product_content_ai.domain.catalog import Attribute, Product
from erp_product_content_ai.domain.content import ContentDraft, ValidationFinding
from erp_product_content_ai.domain.shared import Channel, Sku
from tests.builders.content import FIXED_TIME

_TEXT_FIELDS = ("title", "short_description", "long_description", "meta_title", "meta_description")
CHANNEL = Channel.EMAIL  # default when the case has no ``channel`` key
FIXTURE = (
    Path(__file__).resolve().parents[1] / "fixtures" / "fidelity" / "hidden_hallucinations.yaml"
)


@dataclass(frozen=True)
class HiddenCase:
    id: str
    why: str
    product: Product
    draft: ContentDraft
    field: str
    expect: dict[str, Any]

    @property
    def catch_by(self) -> str:
        return str(self.expect["catch_by"])

    @property
    def channel(self) -> Channel:
        return self.draft.channel

    def about_the_case(self, finding: ValidationFinding) -> bool:
        """False only for a length finding on a text field the case left empty
        (the mandatory meta tags of ``site``)."""
        left_empty = finding.field in _TEXT_FIELDS and finding.field != self.field
        return not (finding.check == "lengths" and left_empty)


def _attributes(raw: dict[str, Any]) -> list[Attribute]:
    out = []
    for key, value in raw.items():
        if isinstance(value, dict):
            out.append(Attribute(key=key, value=value["value"], unit=value["unit"]))
        else:
            out.append(Attribute(key=key, value=value))
    return out


def _case(raw: dict[str, Any]) -> HiddenCase:
    data = raw["product"]
    sku = Sku(raw["id"].split("-")[0])
    product = Product(
        source_id=1,
        sku=sku,
        name=data["name"],
        category=data["category"],
        price=100.0,
        attributes=_attributes(data["attributes"]),
    )
    fields = dict.fromkeys(_TEXT_FIELDS, "")
    fields[raw["field"]] = raw["text"]
    draft = ContentDraft(
        sku=sku,
        channel=Channel(raw.get("channel", CHANNEL.value)),
        bullets=[],
        cited_attributes=list(raw.get("cited_attributes", [])),
        model="hand-written",
        prompt_version="fixture",
        generated_at=FIXED_TIME,
        **fields,
    )
    return HiddenCase(
        id=raw["id"],
        why=raw["why"],
        product=product,
        draft=draft,
        field=raw["field"],
        expect=raw["expect"],
    )


@cache
def hidden_cases() -> tuple[HiddenCase, ...]:
    data = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    return tuple(_case(raw) for raw in data["cases"])


def cases_caught_by(*layers: str) -> list[HiddenCase]:
    return [c for c in hidden_cases() if c.catch_by in layers]
