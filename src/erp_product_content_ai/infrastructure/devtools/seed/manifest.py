"""data/seed_manifest.json: which SKU carries which planted problem.

Read by people and by the evaluation to know what normalization was expected
to catch. Deterministic: no timestamps, so the same seed gives the same file.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from erp_product_content_ai.domain.catalog import PRODUCT_TYPE, CatalogRules
from erp_product_content_ai.infrastructure.devtools.seed.models import (
    DIRT_TARGETS,
    ContradictionKind,
    DirtKind,
    SeedCatalog,
    SeedProduct,
)

MANIFEST_VERSION = 2  # T18: profile, product types, thin_data


def build_manifest(catalog: SeedCatalog, config: CatalogRules) -> dict[str, Any]:
    total = len(catalog.products)
    per_kind = Counter(kind for p in catalog.products for kind in {d.kind for d in p.dirt})
    subtypes = Counter(d.subtype for p in catalog.products for d in p.dirt if d.subtype)
    types = {p.sku: _product_type(p, config) for p in catalog.products}
    thin = {p.sku for p in catalog.products if p.has(DirtKind.THIN_DATA)}
    return {
        "manifest_version": MANIFEST_VERSION,
        "task": "T02, T18",
        "profile": catalog.profile,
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
        "product_types": {
            (kind or "-"): {
                "products": sum(1 for t in types.values() if t == kind),
                "thin": sum(1 for sku, t in types.items() if t == kind and sku in thin),
            }
            for kind in sorted(set(types.values()), key=lambda k: k or "")
        },
        "items": {
            p.sku: {
                "name": p.template.name,
                "category": p.category,
                "category_label": config.categories[p.category].label,
                "product_type": types[p.sku],
                "thin_data": p.sku in thin,
                "variant_skus": p.template.skus,
                "dirt": [d.model_dump(mode="json", exclude_none=True) for d in p.dirt],
            }
            for p in catalog.products
        },
    }


def _product_type(product: SeedProduct, config: CatalogRules) -> str | None:
    """Type key of the product (``cafe``, ``mel``...), from its "Tipo de produto" line."""
    labels = {lbl.casefold() for lbl in config.attributes[PRODUCT_TYPE].labels}
    for line in product.template.attribute_lines:
        if line.attribute.casefold() in labels:
            return config.product_type_key(product.category, line.values[0])
    return None


def write_manifest(catalog: SeedCatalog, config: CatalogRules, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(build_manifest(catalog, config), ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")
