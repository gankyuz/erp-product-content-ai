"""Schemas of the models' answers, sent as ``response_format`` (R07-A6, A7).

Only what the model writes: no metadata, no defaults, no extra keys, so the JSON
Schema in strict mode requires every field. Lengths are not in the schema; they
are checked by the deterministic policies (RN-03, R07-A7).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from erp_product_content_ai.domain.content import ContentDraft

SCHEMA_NAME = "product_content"


class DraftAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str
    short_description: str
    long_description: str
    bullets: list[str]
    meta_title: str | None  # null where the channel has no meta tags
    meta_description: str | None
    keywords: list[str]
    cited_attributes: list[str]

    @classmethod
    def response_format(cls) -> dict[str, Any]:
        return {
            "type": "json_schema",
            "json_schema": {
                "name": SCHEMA_NAME,
                "strict": True,
                "schema": cls.model_json_schema(),
            },
        }

    @classmethod
    def from_draft(cls, draft: ContentDraft) -> DraftAnswer:
        """The answer a draft came from, to show the model in a repair."""
        return cls(
            title=draft.title,
            short_description=draft.short_description,
            long_description=draft.long_description,
            bullets=list(draft.bullets),
            meta_title=draft.meta_title or None,
            meta_description=draft.meta_description or None,
            keywords=list(draft.keywords),
            cited_attributes=list(draft.cited_attributes),
        )


# --- fidelity judge (T06) ------------------------------------------------------------

JUDGE_SCHEMA_NAME = "unsupported_claims"

DraftField = Literal[
    "title", "short_description", "long_description", "bullets", "meta_title", "meta_description"
]


class UnsupportedClaim(BaseModel):
    """One claim of the text that has no basis in the product data."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    field: DraftField
    excerpt: str  # copied from the text: the evidence of the finding
    reason: str


class JudgeAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    claims: list[UnsupportedClaim]

    @classmethod
    def response_format(cls) -> dict[str, Any]:
        return {
            "type": "json_schema",
            "json_schema": {
                "name": JUDGE_SCHEMA_NAME,
                "strict": True,
                "schema": inline_refs(cls.model_json_schema()),
            },
        }


def inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """The schema with every ``$ref`` to ``$defs`` replaced by the definition, so a
    nested model is sent as one self-contained object."""
    defs = schema.get("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(defs[node["$ref"].rsplit("/", 1)[-1]])
            return {k: resolve(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    resolved: dict[str, Any] = resolve(schema)
    return resolved
