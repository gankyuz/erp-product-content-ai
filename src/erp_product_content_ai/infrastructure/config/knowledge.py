"""Reads config/knowledge/<category>.yaml: the approved knowledge base (ADR 0011, B).

``check_knowledge`` reads every entry and lists the problems (technical English,
for the ``erp-content knowledge check`` command) and the entries waiting for
approval. ``load_knowledge`` gives the domain only the approved entries and
refuses, with ``KnowledgeError``, a base with any problem:

- an entry without research source, or approved without who and when;
- a category or product type that config/catalog.yaml does not know, or an
  entry in the file of another category;
- a repeated id;
- a blocked term of the entry's category in the text (config/blocked_terms.yaml),
  whatever proof the term accepts: an entry belongs to no product, so nothing
  can prove a claim (ADR 0011, B.4). Rejected entries are not checked.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import ValidationError

from erp_product_content_ai.domain.catalog import (
    CatalogRules,
    KnowledgeBase,
    KnowledgeEntry,
    KnowledgeStatus,
)
from erp_product_content_ai.domain.content import BlockedTerms
from erp_product_content_ai.domain.content.policies import blocked_terms_in

KNOWLEDGE_DIR = "knowledge"


class KnowledgeError(ValueError):
    """The knowledge base has entries that cannot be used (see ``check_knowledge``)."""


@dataclass(frozen=True)
class KnowledgeReport:
    entries: tuple[KnowledgeEntry, ...]  # every valid entry, whatever its status
    problems: tuple[str, ...]  # "file: id: what is wrong"

    @property
    def ok(self) -> bool:
        return not self.problems

    def with_status(self, status: KnowledgeStatus) -> list[KnowledgeEntry]:
        return [e for e in self.entries if e.status == status]


def check_knowledge(
    config_dir: Path, blocked_terms: BlockedTerms, catalog: CatalogRules
) -> KnowledgeReport:
    entries: list[KnowledgeEntry] = []
    problems: list[str] = []
    folder = config_dir / KNOWLEDGE_DIR
    for path in sorted(folder.glob("*.yaml")) if folder.is_dir() else []:
        for raw in _raw_entries(path, problems):
            entry_id = str(raw.get("id", "?"))
            try:
                entry = KnowledgeEntry.model_validate(raw)
            except ValidationError as exc:
                problems += [f"{path.name}: {entry_id}: {_reason(e)}" for e in exc.errors()]
                continue
            found = _problems(entry, path.stem, blocked_terms, catalog)
            problems += [f"{path.name}: {entry.id}: {p}" for p in found]
            if not found:
                entries.append(entry)
    repeated = [i for i, n in Counter(e.id for e in entries).items() if n > 1]
    problems += [f"{i}: repeated id" for i in repeated]
    return KnowledgeReport(entries=tuple(entries), problems=tuple(problems))


def load_knowledge(
    config_dir: Path, blocked_terms: BlockedTerms, catalog: CatalogRules
) -> KnowledgeBase:
    """Only the approved entries; KnowledgeError if any entry has a problem."""
    report = check_knowledge(config_dir, blocked_terms, catalog)
    if not report.ok:
        raise KnowledgeError(
            f"{config_dir / KNOWLEDGE_DIR}: entries refused: " + "; ".join(report.problems)
        )
    return KnowledgeBase(entries=tuple(report.with_status(KnowledgeStatus.APPROVED)))


def _raw_entries(path: Path, problems: list[str]) -> list[dict[str, object]]:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        problems.append(f"{path.name}: expected a list of entries under 'entries'")
        return []
    return entries


def _reason(error: object) -> str:
    message = error.get("msg", "invalid") if isinstance(error, dict) else str(error)
    location = error.get("loc", ()) if isinstance(error, dict) else ()
    where = ".".join(str(part) for part in location)
    return f"{where}: {message}" if where else str(message)


def _problems(
    entry: KnowledgeEntry, file_category: str, blocked_terms: BlockedTerms, catalog: CatalogRules
) -> list[str]:
    scope = entry.applies_to
    category = catalog.categories.get(scope.category)
    if category is None:
        return [f"unknown category {scope.category!r}"]
    out = []
    if scope.category != file_category:
        out.append(f"category {scope.category!r} in the file of {file_category!r}")
    unknown = [t for t in scope.product_types if t not in category.product_types]
    if unknown:
        out.append(f"unknown product types of {scope.category!r}: {unknown}")
    if entry.status != KnowledgeStatus.REJECTED:
        terms = blocked_terms_in(blocked_terms, entry.text, scope.category)
        out += [f"blocked term {t.term!r} ({t.source})" for t in terms]
    return out
