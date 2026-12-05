"""data/seed_manifest.json: which SKU carries which planted problem.

Read by people and by the evaluation to know what normalization was expected
to catch. Deterministic: no timestamps, so the same seed gives the same file.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from erp_product_content_ai.domain.catalog import CatalogRules
from erp_product_content_ai.infrastructure.devtools.seed.models import (
    DIRT_TARGETS,
    ContradictionKind,
    SeedCatalog,
)

MANIFEST_VERSION = 1


def build_manifest(catalog: SeedCatalog, config: CatalogRules) -> dict[str, Any]:
    total = len(catalog.products)
    per_kind = Counter(kind for p in catalog.products for kind in {d.kind for d in p.dirt})
    subtypes = Counter(d.subtype for p in catalog.products for d in p.dirt if d.subtype)
    return {
        "manifest_version": MANIFEST_VERSION,
        "task": "T02",
        "seed": catalog.seed,
        "faker_version": catalog.faker_version,
        "products": total,
        "variants": sum(len(p.template.variants) for p in catalog.products),
        "sku_rule": (
            "items are keyed by product SKU; single-variant products carry it as their "
            "only variant SKU, products with variants carry '<sku>-<color>-<size>'"
        ),
        "dirt": {
            kind.value: {
                "target_share": target,
                "products": per_kind[kind],
                "share": round(per_kind[kind] / total, 4),
            }
            for kind, target in DIRT_TARGETS.items()
        },
        "contradiction_subtypes": {s.value: subtypes[s] for s in ContradictionKind},
        "items": {
            p.sku: {
                "name": p.template.name,
                "category": p.category,
                "category_label": config.categories[p.category].label,
                "variant_skus": p.template.skus,
                "dirt": [d.model_dump(mode="json", exclude_none=True) for d in p.dirt],
            }
            for p in catalog.products
        },
    }


def write_manifest(catalog: SeedCatalog, config: CatalogRules, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(build_manifest(catalog, config), ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")
